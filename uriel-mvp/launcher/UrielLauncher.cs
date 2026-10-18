using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class UrielServer
{
    internal readonly string Project;
    internal readonly int Port;
    internal readonly string Host;
    internal Process Process;
    internal string Url;
    internal bool Owned { get { return Process != null && !Process.HasExited; } }
    private readonly StringBuilder output = new StringBuilder();

    internal UrielServer(string project, int port) { Project = project; Port = port; Host = DetectSharingAddress(); }

    private static bool PrivateAddress(IPAddress address)
    {
        if (address.AddressFamily != AddressFamily.InterNetwork) return false;
        var bytes = address.GetAddressBytes();
        return bytes[0] == 10 || (bytes[0] == 172 && bytes[1] >= 16 && bytes[1] <= 31)
            || (bytes[0] == 192 && bytes[1] == 168);
    }

    internal static string DetectSharingAddress()
    {
        // Prefer home Wi-Fi, then physical Ethernet. Exclude VPN and virtual adapters.
        var addresses = new List<string>();
        foreach (var kind in new[] { NetworkInterfaceType.Wireless80211, NetworkInterfaceType.Ethernet })
        {
          foreach (var adapter in NetworkInterface.GetAllNetworkInterfaces())
          {
            var description = (adapter.Name + " " + adapter.Description).ToLowerInvariant();
            if (adapter.OperationalStatus != OperationalStatus.Up || adapter.NetworkInterfaceType != kind) continue;
            if (description.Contains("zerotier") || description.Contains("hamachi") || description.Contains("virtual")
                || description.Contains("vmware") || description.Contains("tailscale") || description.Contains("vpn")
                || description.Contains("tap-") || description.Contains("tunnel")) continue;
            bool gateway = false;
            foreach (var entry in adapter.GetIPProperties().GatewayAddresses)
                if (PrivateAddress(entry.Address) && !entry.Address.Equals(IPAddress.Any)) gateway = true;
            if (!gateway) continue;
            foreach (var address in adapter.GetIPProperties().UnicastAddresses)
                if (PrivateAddress(address.Address)) addresses.Add(address.Address.ToString());
          }
          if (addresses.Count == 1) return addresses[0];
          if (addresses.Count > 1) throw new InvalidOperationException("Multiple home-network IPv4 addresses were found. Connect only the intended home network before opening Uriel.");
        }
        throw new InvalidOperationException("No connected home Wi-Fi or Ethernet IPv4 address was found. Connect to your home network, then reopen Uriel.");
    }

    internal static bool IsUriel(string url)
    {
        try
        {
            var request = (HttpWebRequest)WebRequest.Create(url + "/openapi.json");
            request.Timeout = 1500;
            request.ReadWriteTimeout = 1500;
            request.Proxy = null;
            using (var response = request.GetResponse())
            using (var reader = new StreamReader(response.GetResponseStream()))
            {
                var schema = reader.ReadToEnd();
                return schema.Contains("\"title\":\"Uriel MVP\"") && schema.Contains("/api/workspace");
            }
        }
        catch (WebException) { return false; }
    }

    private string ExistingServer()
    {
        var target = "http://" + Host + ":" + Port;
        if (IsUriel(target)) return target;
        var candidates = new HashSet<string> { "http://127.0.0.1:" + Port };
        bool occupied = false;
        try
        {
            foreach (var endpoint in IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners())
            {
                if (endpoint.Port != Port) continue;
                occupied = true;
                var address = endpoint.Address;
                if (address.Equals(IPAddress.Any) || address.Equals(IPAddress.IPv6Any))
                    candidates.Add("http://127.0.0.1:" + Port);
                else if (address.AddressFamily == AddressFamily.InterNetwork)
                    candidates.Add("http://" + address + ":" + Port);
                else if (address.AddressFamily == AddressFamily.InterNetworkV6)
                    candidates.Add("http://[" + address + "]:" + Port);
            }
        }
        catch (NetworkInformationException)
        {
            // Restricted Windows accounts can deny listener enumeration. Probe only
            // this computer's addresses; Uvicorn reports any remaining bind conflict.
            foreach (var address in Dns.GetHostAddresses(Dns.GetHostName()))
                if (address.AddressFamily == AddressFamily.InterNetwork)
                    candidates.Add("http://" + address + ":" + Port);
        }
        foreach (var candidate in candidates)
            if (IsUriel(candidate))
                throw new InvalidOperationException("Uriel is already running at " + candidate + " but is not reachable on this home-network address (" + target + "). Stop the old server using its launcher or terminal, then reopen this launcher to enable home-network sharing.");
        if (occupied)
            throw new InvalidOperationException("Port " + Port + " is already in use by another service. Close that service or use the PowerShell launcher with a different port.");
        return null;
    }

    private static void StartOllamaIfNeeded()
    {
        try
        {
            var request = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:11434/api/tags");
            request.Timeout = 1500;
            request.Proxy = null;
            using (request.GetResponse()) { return; }
        }
        catch (WebException) { }
        var exe = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "Ollama", "ollama.exe");
        if (!File.Exists(exe)) return;
        try
        {
            System.Diagnostics.Process.Start(new ProcessStartInfo(exe, "serve") {
                UseShellExecute = false, CreateNoWindow = true, WindowStyle = ProcessWindowStyle.Hidden
            });
        }
        catch (Exception) { /* Uriel can still open for document and OCR work. */ }
    }

    private void Capture(object sender, DataReceivedEventArgs e)
    {
        if (e.Data == null) return;
        lock (output)
        {
            output.AppendLine(e.Data);
            if (output.Length > 6000) output.Remove(0, output.Length - 6000);
        }
    }

    internal void Start(bool startOllama, string dataDirectory)
    {
        if (Process != null && Process.HasExited) { Process.Dispose(); Process = null; }
        var python = Path.Combine(Project, ".venv", "Scripts", "python.exe");
        var script = Path.Combine(Project, "scripts", "desktop_server.py");
        if (!File.Exists(python) || !File.Exists(script) || !File.Exists(Path.Combine(Project, "frontend", "index.html")))
            throw new InvalidOperationException("Uriel's installed files were not found. Keep Uriel.exe in the main project folder beside the uriel-mvp folder. The Python environment and dependencies must already be installed; see README.md.");
        Url = ExistingServer();
        if (Url != null) return;
        if (startOllama) StartOllamaIfNeeded();
        lock (output) { output.Clear(); }
        var info = new ProcessStartInfo(python, "-u \"" + script + "\" --host " + Host + " --port " + Port) {
            WorkingDirectory = Project, UseShellExecute = false, CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden, RedirectStandardInput = true,
            RedirectStandardOutput = true, RedirectStandardError = true
        };
        if (dataDirectory != null) info.EnvironmentVariables["URIEL_DATA"] = dataDirectory;
        Process = new Process { StartInfo = info };
        Process.OutputDataReceived += Capture;
        Process.ErrorDataReceived += Capture;
        Process.Start();
        Process.BeginOutputReadLine();
        Process.BeginErrorReadLine();
        Url = "http://" + Host + ":" + Port;
        var timeout = DateTime.UtcNow.AddSeconds(45);
        while (DateTime.UtcNow < timeout)
        {
            if (Process.HasExited)
                throw new InvalidOperationException("Uriel could not start.\r\n\r\n" + Diagnostics());
            if (IsUriel(Url)) return;
            Thread.Sleep(300);
        }
        // Keep ownership so the window can stop a slow-starting process safely.
        throw new InvalidOperationException("Uriel is taking longer than expected to start. Use Stop server before trying again.\r\n\r\n" + Diagnostics());
    }

    internal string Diagnostics() { lock (output) { return output.ToString(); } }

    internal void Stop()
    {
        if (!Owned) return;
        try { Process.StandardInput.WriteLine("stop"); Process.StandardInput.Flush(); }
        catch (IOException) { if (Process.HasExited) return; throw; }
        // Allow pending comparisons and SQLite writes to finish; never kill another server.
        Process.WaitForExit();
        Process.Dispose();
        Process = null;
    }
}

internal sealed class LauncherWindow : Form
{
    private readonly UrielServer server;
    private readonly Label status = new Label();
    private readonly LinkLabel address = new LinkLabel();
    private readonly Button start = new Button();
    private readonly Button open = new Button();
    private readonly Button stop = new Button();
    private bool busy;
    private bool closing;
    private bool allowClose;
    private readonly System.Windows.Forms.Timer monitor = new System.Windows.Forms.Timer();

    internal LauncherWindow(string project)
    {
        server = new UrielServer(project, 8000);
        Text = "Uriel";
        Font = new Font("Segoe UI", 10);
        BackColor = Color.FromArgb(244, 239, 230);
        ForeColor = Color.FromArgb(63, 13, 12);
        ClientSize = new Size(620, 315);
        MinimumSize = new Size(636, 354);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        var title = new Label { Text = "Uriel", Font = new Font("Georgia", 26, FontStyle.Bold), Location = new Point(26, 18), AutoSize = true };
        var subtitle = new Label { Text = "Evidence corroboration workspace", Location = new Point(29, 76), AutoSize = true };
        status.SetBounds(29, 113, 560, 48);
        status.Text = "Preparing your workspace...";
        address.SetBounds(29, 165, 560, 24);
        address.LinkColor = ForeColor;
        address.LinkClicked += delegate { OpenBrowser(); };
        start.Text = "Start server"; start.SetBounds(29, 205, 160, 38);
        open.Text = "Open workspace"; open.SetBounds(201, 205, 180, 38);
        stop.Text = "Stop server"; stop.SetBounds(393, 205, 160, 38);
        start.Click += async delegate { await StartServer(); };
        open.Click += delegate { OpenBrowser(); };
        stop.Click += async delegate { await StopServer(false); };
        var footer = new Label {
            Text = "Share the address above with trusted devices on your home network.\r\nKeep this window open. Anyone who can reach Uriel can access its workspace.",
            Location = new Point(29, 260), Size = new Size(565, 44), Font = new Font("Segoe UI", 9)
        };
        Controls.AddRange(new Control[] { title, subtitle, status, address, start, open, stop, footer });
        Shown += async delegate { await StartServer(); };
        FormClosing += async delegate(object sender, FormClosingEventArgs e) {
            if (allowClose) return;
            if (busy) { e.Cancel = true; return; }
            if (server.Owned) { e.Cancel = true; await StopServer(true); }
        };
        monitor.Interval = 1500;
        monitor.Tick += delegate {
            if (!busy && server.Process != null && server.Process.HasExited)
            {
                status.Text = "The Uriel server has stopped. Click Start server to reopen it.";
                address.Text = ""; start.Enabled = true; stop.Enabled = false; open.Enabled = false;
            }
        };
        monitor.Start();
    }

    private async Task StartServer()
    {
        if (busy) return;
        busy = true;
        start.Enabled = open.Enabled = stop.Enabled = false;
        status.Text = "Starting Uriel and checking the local model service...";
        try
        {
            await Task.Run(() => server.Start(true, null));
            address.Text = server.Url;
            status.Text = server.Owned ? "Uriel is running on your home network. Share the address below." : "Uriel is already running on your home network. That server will stay running.";
            open.Enabled = true; stop.Enabled = server.Owned;
            OpenBrowser();
        }
        catch (Exception error)
        {
            status.Text = "Uriel could not finish starting.";
            MessageBox.Show(this, error.Message, "Uriel startup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            stop.Enabled = server.Owned; start.Enabled = !server.Owned;
        }
        finally { busy = false; }
    }

    private void OpenBrowser()
    {
        if (String.IsNullOrEmpty(server.Url)) return;
        try { System.Diagnostics.Process.Start(new ProcessStartInfo(server.Url) { UseShellExecute = true }); }
        catch (Exception error) { MessageBox.Show(this, "Open " + server.Url + " in your browser.\r\n" + error.Message, "Open Uriel"); }
    }

    private async Task StopServer(bool closeAfter)
    {
        if (busy) return;
        busy = true; closing = closeAfter;
        start.Enabled = open.Enabled = stop.Enabled = false;
        status.Text = "Stopping safely. Any running comparison must finish first...";
        try
        {
            await Task.Run(() => server.Stop());
            status.Text = "Uriel is stopped. Saved case data stays on this computer.";
            address.Text = ""; start.Enabled = true;
            if (closing) { allowClose = true; Close(); }
        }
        catch (Exception error)
        {
            status.Text = "The server could not finish stopping. Keep this window open.";
            stop.Enabled = server.Owned;
            MessageBox.Show(this, error.Message, "Stop Uriel", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally { busy = false; }
    }
}

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        var root = AppDomain.CurrentDomain.BaseDirectory;
        var project = Path.Combine(root, "uriel-mvp");
        if (args.Length == 1 && args[0] == "--smoke-test") return SmokeTest(project);
        // One launcher window per Windows login; a second double-click opens the running app.
        bool created;
        using (var singleInstance = new Mutex(true, "Local\\UrielMvpLauncher", out created))
        {
            if (!created)
            {
                string existingUrl;
                try { existingUrl = "http://" + UrielServer.DetectSharingAddress() + ":8000"; }
                catch (Exception error) { MessageBox.Show(error.Message, "Uriel home network setup"); return 1; }
                if (UrielServer.IsUriel(existingUrl))
                    System.Diagnostics.Process.Start(new ProcessStartInfo(existingUrl) { UseShellExecute = true });
                else MessageBox.Show("The Uriel launcher is already open. Check its window for startup progress.", "Uriel");
                return 0;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            try { Application.Run(new LauncherWindow(project)); }
            catch (Exception error) { MessageBox.Show(error.Message, "Uriel network setup", MessageBoxButtons.OK, MessageBoxIcon.Warning); return 1; }
        }
        return 0;
    }

    private static int SmokeTest(string project)
    {
        var qa = Path.Combine(project, "data", "qa", "exe-launcher");
        Directory.CreateDirectory(qa);
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        var server = new UrielServer(project, port);
        var result = Path.Combine(qa, "verification.txt");
        try
        {
            server.Start(false, qa);
            if (!server.Owned || !UrielServer.IsUriel(server.Url)) throw new Exception("Server did not become ready.");
            if (IPAddress.IsLoopback(IPAddress.Parse(server.Host))) throw new Exception("Sharing selected a loopback address.");
            if (UrielServer.IsUriel("http://127.0.0.1:" + port)) throw new Exception("Server should bind only the selected LAN interface.");
            var second = new UrielServer(project, port);
            second.Start(false, qa);
            if (second.Owned || second.Url != server.Url) throw new Exception("Existing server was not reused.");
            second.Stop();
            if (!UrielServer.IsUriel(server.Url)) throw new Exception("Attached launcher stopped another server.");
            server.Stop();
            if (UrielServer.IsUriel(server.Url)) throw new Exception("Owned server did not stop.");
            server.Start(false, qa);
            if (!UrielServer.IsUriel(server.Url)) throw new Exception("Server could not restart.");
            server.Stop();
            File.WriteAllText(result, "PASS: executable bound an isolated Uriel server to home-network address " + server.Host + ", verified readiness over that address (not loopback), reused an existing server without owning/stopping it, shut down its own server gracefully, and restarted successfully.\r\nNo real case data was used.\r\n");
            return 0;
        }
        catch (Exception error)
        {
            File.WriteAllText(result, "FAIL: " + error + "\r\n" + server.Diagnostics());
            return 1;
        }
        finally { server.Stop(); }
    }
}
