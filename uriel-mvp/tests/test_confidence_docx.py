import unittest
from io import BytesIO
from zipfile import ZipFile
from unittest.mock import patch
from uriel import corroborate, ingest


class ConfidenceAndWord(unittest.TestCase):
    def test_model_confidence_is_validated_without_inventing_scores(self):
        a = {"id": 1, "filename": "a.txt", "pages": [{"page": 1, "text": "Ben was at the warehouse."}]}
        b = {"id": 2, "filename": "b.txt", "pages": [{"page": 1, "text": "Ben was at home."}]}
        for raw, expected in [("high", "high"), (" Medium ", "medium"), ("low", "low"), (95, None), (None, None), ("certain", None)]:
            with self.subTest(raw=raw), patch.object(corroborate.ollama, "chat_json", return_value={"links": [
                {"a_quote": a["pages"][0]["text"], "b_quote": b["pages"][0]["text"],
                 "relation": "contradicts", "confidence": raw}]}):
                link = corroborate.corroborate(a, b)["links"][0]
                self.assertEqual(link["confidence"], expected)
                self.assertIsNone(link["review"])

    def test_word_paragraphs_tables_and_tabs_keep_reading_order(self):
        data = BytesIO()
        with ZipFile(data, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>First claim</w:t><w:tab/><w:t>9 PM</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Second claim</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
        pages = ingest.ingest("statement.docx", data.getvalue())
        self.assertEqual(pages, [{"page": 1, "text": "First claim\t9 PM\nSecond claim", "method": "docx-text"}])

    def test_word_rejects_entity_declarations(self):
        data = BytesIO()
        with ZipFile(data, "w") as z:
            z.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY x "claim">]><x>&x;</x>')
        with self.assertRaises(ValueError):
            ingest.ingest("bad.docx", data.getvalue())
