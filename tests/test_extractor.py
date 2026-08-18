import pytest
from app.pipeline.extractor import Extractor, _parse_frac

e = Extractor()

class TestFracParser:
    def test_half(self): assert _parse_frac("1/2") == 0.5
    def test_mixed(self): assert _parse_frac("4-1/2") == 4.5
    def test_decimal(self): assert _parse_frac(".045") == 0.045
    def test_whole(self): assert _parse_frac("7") == 7.0
    def test_quarter(self): assert _parse_frac("1/4") == 0.25

class TestClassification:
    def test_cut_off(self):
        r = e.classify("49-94-0013 Milw 5\"x.045\"x7/8\" Metal Cut Off Disc")
        assert "Cut-Off" in r.name
    def test_disc(self):
        r = e.classify("3MABR-7100075678 3M 775L Stikit Film P150 - Cubitron II 50 Disc/Box")
        assert "Disc" in r.name
    def test_decking(self):
        r = e.classify("ADB15516CS 1x6-16' Coastline Sq Edge - Vintage Azek PVC Decking")
        assert "Decking" in r.name
    def test_fascia(self):
        r = e.classify("ADR5117512CS 1x12-12' Coastline - Vintage Azek PVC Fascia")
        assert "Fascia" in r.name
    def test_dishwasher(self):
        r = e.classify("PDT715SYVFS GE Dishwasher SS")
        assert "Dishwasher" in r.name
    def test_dryer(self):
        r = e.classify("DF7004WE Speed Queen Elect Dryer Wh")
        assert "Dryer" in r.name
    def test_railing(self):
        r = e.classify("543302126 6' Wh Select T-Rail Kit Horiz - w/Sq Composite Balusters")
        assert "Railing" in r.name
    def test_post(self):
        r = e.classify("543340896 4x4-37\" Black Alum Post Sleeve Select Alum Railing")
        assert "Post" in r.name

class TestDiscDimensions:
    def test_standard(self):
        fields = e.extract_disc_dimensions('5"x.045"x7/8"')
        keys = {f.key for f in fields}
        assert "diameter" in keys and "thickness" in keys and "arbor_size" in keys
        d = next(f for f in fields if f.key=="diameter")
        assert d.value == 5.0
        t = next(f for f in fields if f.key=="thickness")
        assert abs(t.value - 0.045) < 0.001
    def test_mixed_frac(self):
        fields = e.extract_disc_dimensions('6-1/2"x1/8"x5/8"')
        d = next(f for f in fields if f.key=="diameter")
        assert d.value == 6.5

class TestGrit:
    def test_p_grit(self):
        r = e.extract_grit("P150 - Cubitron II")
        assert r and r.value == "P150"
    def test_numeric_grit(self):
        r = e.extract_grit("220 grit")
        assert r and "220" in r.value

class TestDeckDimensions:
    def test_standard(self):
        fields = e.extract_deck_dimensions("1x6-16' Coastline Sq Edge")
        keys = {f.key for f in fields}
        assert "thickness" in keys and "width" in keys and "length" in keys
    def test_thick(self):
        fields = e.extract_deck_dimensions("7/8nx6-20'")
        t = next((f for f in fields if f.key=="thickness"), None)
        assert t and t.value == 0.875
    def test_fascia(self):
        fields = e.extract_deck_dimensions("1x12-12'")
        w = next((f for f in fields if f.key=="width"), None)
        assert w and w.value == 12.0

class TestDeckColor:
    def test_coastline(self):
        r = e.extract_deck_color("1x6-16' Coastline Sq Edge")
        assert r and r.value == "Coastline"
    def test_carmel(self):
        r = e.extract_deck_color("1x6-16' Carmel Grooved")
        assert r and r.value == "Carmel"

class TestEdgeProfile:
    def test_sq(self):
        r = e.extract_edge_profile("Sq Edge")
        assert r and r.value == "Square Edge"
    def test_grooved(self):
        r = e.extract_edge_profile("Grooved")
        assert r and r.value == "Grooved"

class TestBrand:
    def test_from_hint(self):
        r = e.extract_brand("", "TREX")
        assert r and r.value == "TREX"
    def test_from_text(self):
        r = e.extract_brand("3M 775L Stikit Film P150", "")
        assert r and r.value == "3M"
    def test_unbranded_skipped(self):
        r = e.extract_brand("", "-- Unbranded --")
        assert r is None

class TestQuantity:
    def test_disc_box(self):
        r = e.extract_quantity("50 Disc/Box")
        assert r and r.value == 50
    def test_6pc(self):
        r = e.extract_quantity("6pc")
        assert r and r.value == 6