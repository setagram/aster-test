// Запуск: node tests/test_search.js
const fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "../shell/js/Search.js"), "utf8").replace(/^\.pragma library/m, "");
const S = new Function(src + "; return {layoutSwap, calc, rank, complete};")();
let bad = 0;
function eq(a, b, n) { if (JSON.stringify(a) !== JSON.stringify(b)) { bad++; console.log("FAIL", n, JSON.stringify(a), "!=", JSON.stringify(b)); } }

eq(S.layoutSwap("ghbdtn"), "привет", "en->ru");
eq(S.layoutSwap("фыеук"), "aster", "ru->en");
eq(S.layoutSwap("[hjvbev"), "хромиум", "bracket");
eq(S.calc("2+2"), "4", "add");
eq(S.calc("2+2*2"), "6", "prec");
eq(S.calc("(1+2)*3"), "9", "paren");
eq(S.calc("2^3^2"), "512", "pow right assoc");
eq(S.calc("-3+5"), "2", "unary");
eq(S.calc("10/4"), "2.5", "div");
eq(S.calc("1,5*2"), "3", "comma");
eq(S.calc("50%*200"), "100", "percent");
eq(S.calc("sqrt(16)+1"), "5", "sqrt");
eq(S.calc("0.1+0.2"), "0.3", "float");
eq(S.calc("5"), null, "single number");
eq(S.calc("firefox"), null, "word");
eq(S.calc("2+"), null, "bad");
eq(S.calc("1/0"), null, "inf");
eq(S.calc("process.exit()"), null, "no eval");

const apps = [
  { name: "Firefox", generic: "Web Browser", id: "firefox", keywords: "internet" },
  { name: "Chromium", generic: "Web Browser", id: "chromium", keywords: "" },
  { name: "Telegram", generic: "", id: "org.telegram.desktop", keywords: "chat" },
  { name: "Kitty", generic: "Terminal", id: "kitty", keywords: "" },
];
eq(S.rank("fire", apps)[0].name, "Firefox", "prefix");
eq(S.rank("ашкуащч", apps)[0].name, "Firefox", "ru layout of firefox");
eq(S.rank("срщьшгь", apps)[0].name, "Chromium", "ru typed chromium");
eq(S.rank("еудупкфь", apps)[0].name, "Telegram", "ru typed telegram");
eq(S.rank("телеграм", apps).length, 0, "no transliteration (по замыслу)");
eq(S.rank("term", apps)[0].name, "Kitty", "generic");
eq(S.rank("zzzz", apps).length, 0, "none");
eq(S.complete("gi", ["git", "gimp", "grep", "sigil"]), ["git", "gimp", "sigil"], "complete");
console.log(bad ? bad + " failed" : "all ok");
process.exit(bad ? 1 : 0);
