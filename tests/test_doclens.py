import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from doclens import (Block, Document, chunk_document, classify, correct_block,  # noqa: E402
                     degraded_scan_doc, detect_columns, evaluate_fields,
                     extract_table, invoice_doc, process, reading_order,
                     report_doc, route_document, run_evaluation)
from doclens.samples import INVOICE_GOLD, REPORT_READING_ORDER  # noqa: E402


class DoclensTests(unittest.TestCase):
    def test_header_footer_heading_classification(self):
        doc = invoice_doc()
        roles = {cb.block.id: cb.role for cb in reading_order(doc)}
        self.assertEqual(roles["h1"], "header")
        self.assertEqual(roles["ft1"], "footer")
        self.assertEqual(roles["t00"], "table_cell")

    def test_two_column_reading_order(self):
        ids = [cb.block.id for cb in reading_order(report_doc())]
        self.assertEqual(ids, REPORT_READING_ORDER)

    def test_detect_columns_two(self):
        doc = report_doc()
        body = [b for b in doc.blocks if b.id in {"l1","l2","l3","r1","r2","r3"}]
        self.assertEqual(len(detect_columns(body)), 2)

    def test_table_grid_shape_and_header(self):
        r = process(invoice_doc())
        t = r.tables[0]
        self.assertEqual((t.n_rows, t.n_cols), (4, 4))
        self.assertEqual(t.header, ["Description", "Qty", "Unit Price", "Amount"])
        self.assertEqual(t.rows[1][0], "Analytics Suite")

    def test_table_column_total_matches_subtotal(self):
        t = process(invoice_doc()).tables[0]
        self.assertEqual(t.column_totals(3), 1793.00)

    def test_table_markdown(self):
        md = process(invoice_doc()).tables[0].to_markdown()
        self.assertIn("| Description | Qty |", md)

    def test_table_empty_cells_preserved(self):
        cells = [Block("a", "A", 0, 0, 50, 10, kind_hint="table_cell"),
                 Block("b", "B", 100, 0, 150, 10, kind_hint="table_cell"),
                 Block("c", "1", 0, 20, 50, 30, kind_hint="table_cell")]
        t = extract_table(cells)
        self.assertEqual(t.rows[1], ["1", ""])

    def test_table_empty_input(self):
        self.assertEqual(extract_table([]).rows, [])

    def test_invoice_fields_extracted(self):
        fields = {f.name: f.value for f in process(invoice_doc()).fields}
        for k, v in INVOICE_GOLD.items():
            self.assertEqual(fields.get(k), v, k)

    def test_low_confidence_correction_logged(self):
        r = process(invoice_doc())
        raws = [c.raw for c in r.corrections]
        self.assertIn("Inv0ice", raws)
        self.assertIn("Tota1:", raws) if "Tota1:" in raws else self.assertTrue(
            any("Tota" in x for x in raws))

    def test_high_confidence_never_corrected(self):
        b = Block("x", "Inv0ice total", 0, 0, 100, 10, confidence=0.99)
        text, corr = correct_block(b)
        self.assertEqual(text, "Inv0ice total")
        self.assertEqual(corr, [])

    def test_numeric_confusion_correction(self):
        b = Block("x", "Amount 1,2O0.00", 0, 0, 100, 10, confidence=0.6)
        text, corr = correct_block(b)
        self.assertIn("1,200.00", text)
        self.assertTrue(corr)

    def test_label_value_adjacent_blocks(self):
        doc = Document("form", [
            Block("a", "Invoice No:", 48, 100, 160, 116, 0.95),
            Block("b", "INV-9", 200, 100, 300, 116, 0.95),
            Block("c", "Total:", 48, 130, 160, 146, 0.95),
            Block("d", "$42.00", 200, 130, 300, 146, 0.95)])
        fields = {f.name: f.value for f in process(doc).fields}
        self.assertEqual(fields["invoice_number"], "INV-9")
        self.assertEqual(fields["total"], "$42.00")

    def test_chunking_keeps_table_whole_and_drops_footer(self):
        r = process(invoice_doc())
        kinds = [c.kind for c in r.chunks]
        self.assertIn("table", kinds)
        self.assertFalse(any("Page 1 of 1" in c.text for c in r.chunks))

    def test_chunk_heading_prefix_and_confidence(self):
        r = process(report_doc())
        self.assertTrue(any(c.heading == "Executive Summary" for c in r.chunks))
        self.assertTrue(all(0 <= c.avg_confidence <= 1 for c in r.chunks))

    def test_chunk_max_chars_split(self):
        blocks = [Block("h", "Section", 48, 84, 300, 104, 0.97, font_size=16)]
        blocks += [Block(f"b{i}", "word " * 40, 48, 120 + i * 30, 560, 140 + i * 30, 0.95)
                   for i in range(6)]
        doc = Document("long", blocks)
        chunks = chunk_document(reading_order(doc), [], max_chars=300)
        self.assertGreater(len(chunks), 1)

    def test_routing_clean_invoice_text(self):
        r = process(invoice_doc())
        self.assertEqual(r.routing.route, "text")

    def test_routing_degraded_scan_vision_or_hybrid(self):
        r = process(degraded_scan_doc())
        self.assertIn(r.routing.route, {"vision", "hybrid"})
        self.assertTrue(r.routing.reasons)

    def test_routing_empty_document(self):
        d = route_document(Document("empty", []), [])
        self.assertEqual(d.route, "text")

    def test_field_evaluation_perfect_and_imperfect(self):
        perfect = evaluate_fields(process(invoice_doc()).fields, INVOICE_GOLD)
        self.assertEqual(perfect.recall, 1.0)
        empty = evaluate_fields([], INVOICE_GOLD)
        self.assertEqual((empty.precision, empty.recall), (0.0, 0.0))

    def test_run_evaluation_numbers(self):
        ev = run_evaluation()
        self.assertEqual(ev["reading_order_accuracy"], 1.0)
        self.assertGreaterEqual(ev["field_f1"], 0.8)

    def test_classify_image_and_heading(self):
        doc = degraded_scan_doc()
        roles = {cb.block.id: cb.role for cb in reading_order(doc)}
        self.assertEqual(roles["img1"], "image")
        self.assertEqual(classify(Block("h", "Title", 48, 90, 300, 112, font_size=18), doc), "heading")

    def test_multi_page_order(self):
        doc = Document("mp", [Block("p2", "Second page", 48, 100, 300, 116, page=2),
                              Block("p1", "First page", 48, 100, 300, 116, page=1)])
        self.assertEqual([cb.block.id for cb in reading_order(doc)], ["p1", "p2"])

    def test_confidence_report_low_blocks(self):
        r = process(invoice_doc())
        self.assertIn("f1", r.confidence["low_blocks"])
        self.assertLess(r.confidence["avg"], 1.0)

    def test_source_labelled_simulated(self):
        self.assertEqual(process(invoice_doc()).source, "simulated-ocr")


if __name__ == "__main__":
    unittest.main()
