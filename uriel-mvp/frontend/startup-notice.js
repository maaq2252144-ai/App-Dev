/* A page-level acknowledgment, not authentication or consent for evidence subjects. */
function startupNoticeAcknowledged() {
  return document.getElementById('noticeAcknowledgment')?.checked === true;
}
function updateNoticeAcknowledgment() {
  document.getElementById('openWorkspace').disabled = !startupNoticeAcknowledged();
  document.getElementById('entryError').textContent = '';
}
function declineStartupNotice() {
  document.getElementById('noticeAcknowledgment').checked = false;
  updateNoticeAcknowledgment();
  document.getElementById('noticeForm').hidden = true;
  document.getElementById('noticeDeclined').hidden = false;
  document.getElementById('reviewNotice').focus();
}
function reviewStartupNotice() {
  document.getElementById('noticeDeclined').hidden = true;
  document.getElementById('noticeForm').hidden = false;
  document.getElementById('noticeAcknowledgment').focus();
}
