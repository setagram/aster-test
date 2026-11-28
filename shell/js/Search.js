.pragma library

// ---------- раскладка ru <-> en ----------
var EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,./`";
var RU = "йцукенгшщзхъфывапролджэячсмитьбю.ё";

function layoutSwap(s) {
    var low = s.toLowerCase();
    var hasCyr = /[а-яё]/.test(low);
    var from = hasCyr ? RU : EN, to = hasCyr ? EN : RU;
    var out = "";
    for (var i = 0; i < low.length; i++) {
        var k = from.indexOf(low[i]);
        out += k >= 0 ? to[k] : low[i];
    }
    return out;
}

// ---------- калькулятор ----------
function calc(src) {
    var s = (src || "").trim().toLowerCase();
    if (!s) return null;
    s = s.replace(/×|х(?=\s*[\d(])/g, "*").replace(/÷|:/g, "/").replace(/,/g, ".");
    if (!/^[0-9a-z+\-*\/^%().\s]+$/.test(s)) return null;
    if (!/[+\-*\/^%]|[a-z]\s*\(/.test(s)) return null; // одно число / слово — не выражение

    var pos = 0;
    function ws() { while (pos < s.length && s[pos] === " ") pos++; }
    function fail() { throw 0; }
    var FN = { sqrt: Math.sqrt, sin: Math.sin, cos: Math.cos, tan: Math.tan,
               log: Math.log10, ln: Math.log, abs: Math.abs };
    var CONST = { pi: Math.PI, e: Math.E };

    function primary() {
        ws();
        var m;
        if (s[pos] === "(") {
            pos++; var v = expr(); ws();
            if (s[pos] !== ")") fail();
            pos++; return v;
        }
        m = /^\d*\.?\d+(e[+-]?\d+)?|^\d+\./.exec(s.slice(pos));
        if (m) { pos += m[0].length; return parseFloat(m[0]); }
        m = /^[a-z]+/.exec(s.slice(pos));
        if (m) {
            var name = m[0]; pos += name.length; ws();
            if (name in CONST) return CONST[name];
            if (name in FN && s[pos] === "(") {
                pos++; var a = expr(); ws();
                if (s[pos] !== ")") fail();
                pos++; return FN[name](a);
            }
        }
        fail();
    }
    function postfix() {
        var v = primary(); ws();
        while (s[pos] === "%") { v /= 100; pos++; ws(); }
        return v;
    }
    function unary() {
        ws();
        if (s[pos] === "-") { pos++; return -unary(); }
        if (s[pos] === "+") { pos++; return unary(); }
        return power();
    }
    function power() {
        var b = postfix(); ws();
        if (s[pos] === "^") { pos++; return Math.pow(b, unary()); }
        return b;
    }
    function term() {
        var v = unary(); ws();
        while (s[pos] === "*" || s[pos] === "/") {
            var op = s[pos++]; var r = unary();
            v = op === "*" ? v * r : v / r; ws();
        }
        return v;
    }
    function expr() {
        var v = term(); ws();
        while (s[pos] === "+" || s[pos] === "-") {
            var op = s[pos++]; var r = term();
            v = op === "+" ? v + r : v - r; ws();
        }
        return v;
    }
    try {
        var res = expr(); ws();
        if (pos !== s.length || !isFinite(res)) return null;
        return String(parseFloat(res.toPrecision(12)));
    } catch (e) { return null; }
}

// ---------- поиск приложений ----------
function subseq(q, t) {
    var j = 0;
    for (var i = 0; i < t.length && j < q.length; i++) if (t[i] === q[j]) j++;
    return j === q.length;
}

function textScore(q, t) {
    if (!t) return 0;
    t = t.toLowerCase();
    if (t === q) return 100;
    if (t.indexOf(q) === 0) return 85;
    var words = t.split(/[\s\-_.]+/);
    for (var i = 0; i < words.length; i++) if (words[i].indexOf(q) === 0) return 70;
    if (t.indexOf(q) >= 0) return 50;
    if (q.length >= 3 && subseq(q, t)) return 25;
    return 0;
}

function itemScore(q, it) {
    return Math.max(textScore(q, it.name), textScore(q, it.id) * 0.8,
                    textScore(q, it.generic) * 0.6, textScore(q, it.keywords) * 0.5);
}

// items: [{name, generic, id, keywords, ...}]. Ищет по запросу и по его «переключённой» раскладке.
function rank(query, items, limit) {
    var q1 = query.trim().toLowerCase();
    var q2 = layoutSwap(q1);
    var res = [];
    for (var i = 0; i < items.length; i++) {
        var sc = Math.max(itemScore(q1, items[i]), q2 !== q1 ? itemScore(q2, items[i]) : 0);
        if (sc > 0) res.push({ s: sc, it: items[i] });
    }
    res.sort(function (a, b) { return b.s - a.s || a.it.name.localeCompare(b.it.name); });
    return res.slice(0, limit || 30).map(function (r) { return r.it; });
}

function sortByName(items) {
    return items.slice().sort(function (a, b) { return a.name.localeCompare(b.name); });
}

// автодополнение команд: сначала по префиксу, затем по подстроке
function complete(prefix, cmds, limit) {
    if (!prefix) return [];
    var p = prefix.toLowerCase(), a = [], b = [];
    for (var i = 0; i < cmds.length; i++) {
        var c = cmds[i], l = c.toLowerCase();
        if (l === p) continue;
        if (l.indexOf(p) === 0) a.push(c); else if (l.indexOf(p) > 0) b.push(c);
    }
    return a.concat(b).slice(0, limit || 6);
}
