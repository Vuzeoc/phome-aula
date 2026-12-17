// "Pak tasken": læser pak() ud af panelet og prøver den. Kør: node tests/js/test_pak.js
const assert = require("assert"), fs = require("fs"), path = require("path");
const s = fs.readFileSync(path.join(__dirname, "../../custom_components/phome_aula/www/phome-aula-panel.js"), "utf8");
const pak = new Function(s.slice(s.indexOf("const ORD"), s.indexOf("// fra = dage frem")) + ";return pak")();
const p = (...a) => pak(a.map(([navn, skema, medbring]) => ({ dato: "x", navn, skema, medbring: medbring || "" })), "x");
for (const n of ["Dansk, VIKAR: Laura Skovgaard", "Matematik, Turid Holm (TH)", "Natur/teknologi, HNY", "Kultur, A"]) assert.deepEqual(p([n, true]), [], n);
assert.deepEqual(p(["Idræt, ANT", true]), ["idrætstøj (efter skemaet)"]);
assert.deepEqual(p(["Svømning, ", true]), ["svømmetøj og håndklæde (efter skemaet)"]);
assert.deepEqual(p(["Madpakke, tur til skoven"], ["Transport"]), ["tøj efter vejret", "madpakke"]);
assert.deepEqual(p(["Idræt, ANT", true], ["Besked", false, "Idrætstøj og sko"]), ["Idrætstøj og sko"]);  // bekræftet i en besked
console.log("test_pak: ok");
