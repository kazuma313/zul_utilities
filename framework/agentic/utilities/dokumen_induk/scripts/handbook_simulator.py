"""Blok simulator untuk dokumen induk.

simulator menghitung tahap mana yang macet dalam sebuah alur. Setiap tahap
punya kapasitas yang dihitung dari input, misalnya jumlah worker kali 60
dibagi detik per pesan. Tahap menangani sebanyak yang ia mampu. Sisanya
menunggu di depan tahap itu, dan tahap berikutnya hanya menerima yang sudah
ditangani.

Pembaca bisa mengubah setiap input. Nilai awalnya adalah angka yang diukur,
dan asal angka itu tertulis di bawah inputnya. Hasilnya menyebut tahap yang
macet, input terbesar tanpa ada yang menunggu, dan output terbesar.

Rumus ditulis sebagai teks, misalnya "workers * 60 / send_s". Modul ini
mengubahnya menjadi daftar langkah (notasi Polandia terbalik) tanpa eval,
dan JavaScript di halaman menjalankan daftar yang sama. simulate() dan
fungsi teks di sini menghitung hal yang sama dengan SIM_CORE, untuk isi
awal halaman dan untuk test.
"""

from __future__ import annotations

import itertools
import json
import math
import re
from html import escape

INPUT_ID = re.compile(r"[a-z][a-z0-9_]{0,29}")
TOKENS = re.compile(r"\d+(?:\.\d+)?|[a-z][a-z0-9_]*|\S")
FUNCTIONS = ("min", "max")
SIGNS = {"*": "×", "/": "÷"}
PER_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
DURATIONS = (
    (120, 1, "second"),
    (7200, 60, "minute"),
    (172800, 3600, "hour"),
    (math.inf, 86400, "day"),
)
LIMIT = 1e12
MAX_INPUTS = 8
MAX_STAGES = 8
EXPRESSION_CHARS = 120
LABEL_CHARS = 60
UNIT_CHARS = 30
STAGE_UNIT_CHARS = 20
OVERFLOW_CHARS = 200


def _filled(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _short(value, size: int) -> bool:
    return _filled(value) and len(value) <= size


def _number(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return -LIMIT <= value <= LIMIT


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _raw(value) -> str:
    """Angka untuk atribut input HTML, tanpa pemisah ribuan."""
    return str(value) if isinstance(value, int) else repr(float(value))


# ---------------------------------------------------------------------------
# Rumus
# ---------------------------------------------------------------------------


def compile_expression(expression, names) -> list:
    """Rumus atau angka menjadi daftar langkah. ValueError berisi pesan perbaikan."""
    if _number(expression):
        return [["num", float(expression)]]
    if not _filled(expression):
        raise ValueError("tulis rumus atau angka")
    if len(expression) > EXPRESSION_CHARS:
        raise ValueError(f"rumus paling banyak {EXPRESSION_CHARS} huruf")
    tokens = TOKENS.findall(expression)
    code: list = []
    place = _sum(tokens, 0, names, code)
    if place < len(tokens):
        raise ValueError(_unexpected(tokens[place]))
    return code


def _unexpected(token: str) -> str:
    if token[0].isalnum() or token in ("(", ")", ","):
        return f"'{token}' tidak diharapkan di sini"
    return f"tanda '{token}' tidak dikenal; pakai + - * / ( ) min max"


def _sum(tokens: list, place: int, names, code: list) -> int:
    place = _product(tokens, place, names, code)
    while place < len(tokens) and tokens[place] in ("+", "-"):
        operator = tokens[place]
        place = _product(tokens, place + 1, names, code)
        code.append([operator])
    return place


def _product(tokens: list, place: int, names, code: list) -> int:
    place = _unary(tokens, place, names, code)
    while place < len(tokens) and tokens[place] in ("*", "/"):
        operator = tokens[place]
        place = _unary(tokens, place + 1, names, code)
        code.append([operator])
    return place


def _unary(tokens: list, place: int, names, code: list) -> int:
    if place < len(tokens) and tokens[place] == "-":
        place = _unary(tokens, place + 1, names, code)
        code.append(["neg"])
        return place
    return _atom(tokens, place, names, code)


def _atom(tokens: list, place: int, names, code: list) -> int:
    if place >= len(tokens):
        raise ValueError("rumusnya berhenti di tengah; tambahkan angka atau id input")
    token = tokens[place]
    if token in FUNCTIONS:
        return _call(tokens, place, names, code)
    if token == "(":
        place = _sum(tokens, place + 1, names, code)
        if place < len(tokens) and tokens[place] == ")":
            return place + 1
        raise ValueError("kurung ( belum ditutup")
    if token[0].isdigit():
        code.append(["num", float(token)])
    elif token in names:
        code.append(["var", token])
    elif token[0].isalpha():
        raise ValueError(f"'{token}' bukan id input")
    else:
        raise ValueError(_unexpected(token))
    return place + 1


def _call(tokens: list, place: int, names, code: list) -> int:
    name = tokens[place]
    if tokens[place + 1 : place + 2] != ["("]:
        raise ValueError(f"tulis {name}(a, b)")
    place, count = place + 2, 0
    while True:
        place = _sum(tokens, place, names, code)
        count += 1
        if place < len(tokens) and tokens[place] == ",":
            place += 1
        elif place < len(tokens) and tokens[place] == ")":
            code.append([name, count])
            return place + 1
        else:
            raise ValueError(f"tutup {name}( dengan )")


def run(code: list, values: dict) -> float:
    """Menjalankan daftar langkah dengan aturan angka yang sama dengan JavaScript."""
    stack: list = []
    for step in code:
        kind = step[0]
        if kind == "num":
            stack.append(step[1])
        elif kind == "var":
            stack.append(values[step[1]])
        elif kind == "neg":
            stack.append(-stack.pop())
        elif kind in FUNCTIONS:
            found = stack[-step[1] :]
            del stack[-step[1] :]
            pick = min if kind == "min" else max
            stack.append(math.nan if any(map(math.isnan, found)) else pick(found))
        else:
            right, left = stack.pop(), stack.pop()
            stack.append(_apply(kind, left, right))
    return stack[0]


def _apply(operator: str, left: float, right: float) -> float:
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    return _divide(left, right)


def _divide(left: float, right: float) -> float:
    """Pembagian dengan hasil yang sama dengan JavaScript, juga untuk pembagi 0."""
    if right:
        return left / right
    if math.isnan(left) or not left:
        return math.nan
    return math.copysign(math.inf, left) * math.copysign(1.0, right)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


def compile_model(simulator: dict) -> dict:
    """Model untuk simulate() dan JavaScript: satuan, waktu, dan rumus setiap tahap."""
    names = {item["id"] for item in simulator["inputs"]}
    arrivals = next(i for i in simulator["inputs"] if i["id"] == simulator["arrivals"])
    return {
        "arrivals": simulator["arrivals"],
        "arrivals_unit": arrivals["unit"],
        "per": simulator["per"],
        "per_seconds": PER_SECONDS[simulator["per"]],
        "stages": [
            {
                "label": stage["label"],
                "unit": stage["unit"],
                "capacity": compile_expression(stage["capacity"], names),
                "factor": compile_expression(stage.get("factor", 1), names),
                "queue": (
                    compile_expression(stage["queue"], names)
                    if "queue" in stage
                    else None
                ),
                "overflow": stage["overflow"],
            }
            for stage in simulator["stages"]
        ],
    }


def simulate(model: dict, values: dict) -> dict:
    """Hasil model untuk `values`, dihitung sama dengan simulate di SIM_CORE."""
    values = {name: float(value) for name, value in values.items()}
    reach, chain, max_input = values[model["arrivals"]], 1.0, math.inf
    stages, capacities, factors, candidates = [], [], [], []
    for stage in model["stages"]:
        factor = run(stage["factor"], values)
        capacity = run(stage["capacity"], values)
        queue = run(stage["queue"], values) if stage["queue"] is not None else None
        chain *= factor
        candidates.append(_divide(capacity, chain) if chain > 0 else math.inf)
        max_input = _least(max_input, candidates[-1])
        gets = reach * factor
        done = _least(gets, capacity)
        waiting = gets - done
        stages.append(
            {
                "gets": gets,
                "capacity": capacity,
                "load": _divide(gets, capacity),
                "waiting": waiting,
                "queue": queue,
                "fills_in": (
                    _divide(queue, waiting)
                    if queue is not None and waiting > 0
                    else None
                ),
            }
        )
        capacities.append(capacity)
        factors.append(factor)
        reach = done
    max_output = math.inf
    for index, capacity in enumerate(capacities):
        for factor in factors[index + 1 :]:
            capacity *= factor
        max_output = _least(max_output, capacity)
    jam = next((i for i, stage in enumerate(stages) if stage["waiting"] > 0), None)
    limit = candidates.index(max_input) if math.isfinite(max_input) else None
    return {
        "stages": stages,
        "jam": jam,
        "limit": limit,
        "max_input": max_input,
        "max_output": max_output,
        "output": reach,
    }


def _least(left: float, right: float) -> float:
    """Math.min dari JavaScript untuk dua angka: NaN bila salah satunya NaN."""
    return math.nan if math.isnan(left) or math.isnan(right) else min(left, right)


# ---------------------------------------------------------------------------
# Teks hasil, sama dengan fungsi teks di SIM_CORE
# ---------------------------------------------------------------------------


def number(value: float) -> str:
    """Angka untuk dibaca: 0 desimal dari 100, 1 dari 10, selain itu 2."""
    if math.isnan(value):
        return "?"
    if math.isinf(value):
        return "no limit"
    size = abs(value)
    digits = 0 if size >= 100 else 1 if size >= 10 else 2
    scale = 10**digits
    text = f"{math.floor(size * scale + 0.5) / scale:,.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"-{text}" if value < 0 and text != "0" else text


def percent(value: float) -> str:
    if not math.isfinite(value):
        return "?"
    return f"{math.floor(value * 100 + 0.5):,}%"


def duration(amount: float, per_seconds: int) -> str:
    """Lama waktu untuk `amount` kali satuan waktu model, dalam satuan yang paling pas."""
    seconds = amount * per_seconds
    if not math.isfinite(seconds):
        return "?"
    for limit, size, name in DURATIONS:
        if seconds < limit:
            count = math.floor(seconds / size + 0.5)
            return f"{count:,} {name}" + ("" if count == 1 else "s")
    return "?"


def _rate(value: float, unit: str) -> str:
    return f"{number(value)} {unit}" if math.isfinite(value) else number(value)


def _names(names: list) -> str:
    return names[0] if len(names) < 2 else ", ".join(names[:-1]) + " and " + names[-1]


def answer(model: dict, result: dict) -> str:
    """Kalimat jawaban: tahap yang macet, input terbesar dan tahap yang membatasinya."""
    stages = model["stages"]
    jams = [i for i, found in enumerate(result["stages"]) if found["waiting"] > 0]
    if not jams:
        text = "Nothing waits with these values."
    else:
        stage, found = stages[jams[0]], result["stages"][jams[0]]
        text = (
            f"The jam is {stage['label']}: it gets {number(found['gets'])} {stage['unit']} "
            f"per {model['per']} but can handle {number(found['capacity'])}."
        )
        if len(jams) > 1:
            text += (
                f" Work also waits at {_names([stages[i]['label'] for i in jams[1:]])}."
            )
    limit = result["limit"]
    by = f", limited by {stages[limit]['label']}" if limit is not None else ""
    last = f"{stages[-1]['unit']} per {model['per']}"
    return (
        f"{text} Max input with nothing waiting: "
        f"{_rate(result['max_input'], model['arrivals_unit'])}{by}. "
        f"Max output: {_rate(result['max_output'], last)}."
    )


def stage_texts(model: dict, result: dict, index: int) -> dict:
    """Teks satu kartu tahap, dengan kunci yang sama dengan stageTexts di SIM_CORE."""
    stage, found = model["stages"][index], result["stages"][index]
    unit = f"{stage['unit']} per {model['per']}"
    wait = "Nothing waits."
    if found["waiting"] > 0:
        wait = f"{number(found['waiting'])} {unit} wait."
        if found["fills_in"] is not None:
            wait += (
                f" The queue has room for {number(found['queue'])} {stage['unit']} and is "
                f"full after {duration(found['fills_in'], model['per_seconds'])}."
            )
        wait += f" {stage['overflow']}"
    load = found["load"]
    width = 0 if math.isnan(load) else math.floor(min(load, 1) * 100 + 0.5)
    return {
        "gets": f"Gets {number(found['gets'])} {unit}.",
        "cap": f"Can handle {number(found['capacity'])} {unit}.",
        "load": f"Load {percent(load)}",
        "width": f"{width}%",
        "wait": wait,
        "jam": found["waiting"] > 0,
    }


# ---------------------------------------------------------------------------
# Memeriksa
# ---------------------------------------------------------------------------


def check_simulator(simulator, where: str, ctx, errors, warnings) -> None:
    if not isinstance(simulator, dict):
        errors.append(
            f'{where}: tulis {{"title": ..., "per": "minute", "arrivals": ..., '
            '"inputs": [...], "stages": [...]}.'
        )
        return
    before = len(errors)
    if not _filled(simulator.get("title")):
        errors.append(f"{where}.title: tulis judul simulasi.")
    per = simulator.get("per")
    if not (isinstance(per, str) and per in PER_SECONDS):
        errors.append(f"{where}.per: tulis {', '.join(PER_SECONDS)}.")
    names, inputs = _check_inputs(simulator.get("inputs"), where, errors)
    arrivals = simulator.get("arrivals")
    if not (isinstance(arrivals, str) and arrivals in names):
        errors.append(
            f"{where}.arrivals: tulis id input yang berisi jumlah yang datang per satuan waktu."
        )
        arrivals = None
    elif arrivals in inputs and inputs[arrivals]["min"] < 0:
        errors.append(
            f"{where}.arrivals: min input {arrivals} tidak boleh kurang dari 0."
        )
    codes = _check_stages(
        simulator.get("stages"), where, names, arrivals, errors, warnings
    )
    if len(errors) == before:
        _check_corners(inputs, arrivals, codes, where, errors)


def _check_inputs(inputs, where: str, errors) -> tuple[set, dict]:
    """Nama input yang sah dan input yang lengkap, menurut id."""
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= MAX_INPUTS:
        errors.append(f"{where}.inputs: tulis 1 sampai {MAX_INPUTS} input.")
        return set(), {}
    names: set = set()
    found: dict = {}
    for index, item in enumerate(inputs):
        place = f"{where}.inputs[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{place}: harus berupa objek.")
            continue
        name = item.get("id")
        good = (
            isinstance(name, str) and INPUT_ID.fullmatch(name) and name not in FUNCTIONS
        )
        if not good:
            errors.append(
                f"{place}.id: pakai huruf kecil, angka, dan _, diawali huruf, selain min "
                "dan max."
            )
        elif name in names:
            errors.append(f"{place}.id: '{name}' sudah dipakai.")
            good = False
        else:
            names.add(name)
        for key, size, hint in (
            ("label", LABEL_CHARS, "nama input"),
            ("unit", UNIT_CHARS, "satuan, misalnya 'workers' atau 'ms'"),
        ):
            if not _short(item.get(key), size):
                errors.append(
                    f"{place}.{key}: tulis {hint}, paling banyak {size} huruf."
                )
                good = False
        if not _filled(item.get("source")):
            errors.append(
                f"{place}.source: tulis asal nilai awal ini, misalnya dashboard dan waktunya."
            )
        low, value, high = item.get("min"), item.get("value"), item.get("max")
        if not all(map(_number, (low, value, high))):
            errors.append(f"{place}: value, min, dan max harus angka.")
            good = False
        elif not low <= value <= high or low == high:
            errors.append(
                f"{place}: tulis min lebih kecil dari max, dan value di antaranya."
            )
            good = False
        if "step" in item and not (_number(item["step"]) and item["step"] > 0):
            errors.append(f"{place}.step: tulis angka lebih dari 0.")
        if good:
            found[name] = item
    return names, found


def _check_stages(stages, where: str, names: set, arrivals, errors, warnings) -> list:
    """Rumus setiap tahap yang berhasil diubah, menurut nama isiannya."""
    if not isinstance(stages, list) or not 1 <= len(stages) <= MAX_STAGES:
        errors.append(f"{where}.stages: tulis 1 sampai {MAX_STAGES} tahap.")
        return []
    compiled = []
    for index, stage in enumerate(stages):
        place = f"{where}.stages[{index}]"
        if not isinstance(stage, dict):
            errors.append(f"{place}: harus berupa objek.")
            continue
        if not _short(stage.get("label"), LABEL_CHARS):
            errors.append(
                f"{place}.label: tulis nama tahap, paling banyak {LABEL_CHARS} huruf."
            )
        if not _short(stage.get("unit"), STAGE_UNIT_CHARS):
            errors.append(
                f"{place}.unit: tulis yang ditangani tahap ini, misalnya 'messages', paling "
                f"banyak {STAGE_UNIT_CHARS} huruf."
            )
        overflow = stage.get("overflow")
        if not _short(overflow, OVERFLOW_CHARS):
            errors.append(
                f"{place}.overflow: tulis apa yang terjadi pada yang tidak tertangani, "
                f"paling banyak {OVERFLOW_CHARS} huruf."
            )
        elif "\u2014" in overflow:
            warnings.append(
                f"{place}.overflow: ada em dash (tanda pisah panjang). Pakai titik, koma, "
                "atau titik dua."
            )
        codes = {}
        for key in ("capacity", "factor", "queue"):
            if key not in stage:
                if key == "capacity":
                    errors.append(
                        f"{place}.capacity: tulis rumus kapasitas, misalnya "
                        "'workers * 60 / send_s'."
                    )
                continue
            try:
                code = compile_expression(stage[key], names)
            except ValueError as problem:
                errors.append(f"{place}.{key}: {problem}.")
                continue
            if arrivals is not None and ["var", arrivals] in code:
                errors.append(
                    f"{place}.{key}: jangan memakai {arrivals}. Rumus tahap tidak "
                    "bergantung pada jumlah yang datang."
                )
                continue
            codes[key] = code
        compiled.append(codes)
    return compiled


def _check_corners(
    inputs: dict, arrivals: str, stages: list, where: str, errors
) -> None:
    """Rumus tahap harus memberi angka yang masuk akal di setiap ujung rentang input."""
    reported: set = set()
    for values in _corners(inputs, arrivals):
        for index, codes in enumerate(stages):
            for key, code in codes.items():
                value = run(code, values)
                fine = value > 0 if key == "capacity" else value >= 0
                if (index, key) in reported or (math.isfinite(value) and fine):
                    continue
                reported.add((index, key))
                used = sorted({step[1] for step in code if step[0] == "var"})
                at = ", ".join(f"{name} = {number(values[name])}" for name in used)
                rule = "lebih dari 0" if key == "capacity" else "0 atau lebih"
                errors.append(
                    f"{where}.stages[{index}].{key}: hasilnya {number(value)}"
                    + (f" saat {at}" if at else "")
                    + f". Hasilnya harus {rule}; ubah rumusnya atau min dan max inputnya."
                )


def _corners(inputs: dict, arrivals: str):
    """Nilai awal, lalu setiap kombinasi min dan max dari input selain arrivals."""
    start = {name: float(item["value"]) for name, item in inputs.items()}
    yield start
    ranged = [name for name in inputs if name != arrivals]
    for picks in itertools.product(("min", "max"), repeat=len(ranged)):
        values = dict(start)
        for name, pick in zip(ranged, picks):
            values[name] = float(inputs[name][pick])
        yield values


# ---------------------------------------------------------------------------
# Menyusun HTML
# ---------------------------------------------------------------------------


def render_simulator(simulator: dict, ctx) -> str:
    sid = ctx.new_id("sim-")
    model = compile_model(simulator)
    start = {item["id"]: item["value"] for item in simulator["inputs"]}
    result = simulate(model, start)
    fields = "".join(_field(item, sid) for item in simulator["inputs"])
    cards = "".join(
        _card(model, result, index) for index in range(len(model["stages"]))
    )
    data = json.dumps(model, ensure_ascii=False).replace("<", "\\u003c")
    return (
        f'<figure class="sim" id="{sid}"><figcaption>{escape(simulator["title"])}'
        f'</figcaption><script type="application/json" class="model">{data}</script>'
        f'<p class="answer" aria-live="polite">{escape(answer(model, result))}</p>'
        f'<div class="inputs">{fields}</div><button type="button" class="reset" hidden>'
        f'Reset to the starting values</button><ol class="stages">{cards}</ol>'
        f"{_how(simulator)}</figure>"
    )


def _field(item: dict, sid: str) -> str:
    fid = f"{sid}-{item['id']}"
    step = _raw(item["step"]) if "step" in item else "any"
    unit = escape(item["unit"])
    return (
        f'<div class="input"><label for="{fid}">{escape(item["label"])}</label>'
        f'<span class="field"><input id="{fid}" type="number" data-id="{item["id"]}" '
        f'value="{_raw(item["value"])}" min="{_raw(item["min"])}" '
        f'max="{_raw(item["max"])}" step="{step}" disabled><span class="unit">{unit}'
        f'</span></span><p class="src">Starting value {number(item["value"])} {unit}, '
        f'from {escape(item["source"])}.</p></div>'
    )


def _card(model: dict, result: dict, index: int) -> str:
    text = stage_texts(model, result, index)
    label = escape(model["stages"][index]["label"])
    return (
        f'<li class="stage{" jam" if text["jam"] else ""}"><p class="head"><b>{label}</b>'
        f'<span class="tag"{"" if text["jam"] else " hidden"}>Jam</span></p>'
        f'<p class="gets">{escape(text["gets"])}</p><p class="cap">{escape(text["cap"])}</p>'
        f'<div class="meter" aria-hidden="true"><span style="width:{text["width"]}"></span>'
        f'</div><p class="load">{escape(text["load"])}</p>'
        f'<p class="wait">{escape(text["wait"])}</p></li>'
    )


def _how(simulator: dict) -> str:
    """Rumus setiap tahap dengan nama input, dilipat di bawah simulasi."""
    labels = {item["id"]: item["label"] for item in simulator["inputs"]}
    per = simulator["per"]
    items = []
    for stage in simulator["stages"]:
        unit = stage["unit"]
        parts = [(f"Can handle, in {unit} per {per}", stage["capacity"])]
        if "factor" in stage:
            parts.append(
                (f"Gets for each one that reaches it, in {unit}", stage["factor"])
            )
        if "queue" in stage:
            parts.append((f"Room in its queue, in {unit}", stage["queue"]))
        lines = "".join(
            f"<span>{escape(name)}: {escape(_formula(expression, labels))}.</span>"
            for name, expression in parts
        )
        items.append(f"<li><b>{escape(stage['label'])}</b>{lines}</li>")
    return (
        '<details class="how"><summary>How the numbers are calculated</summary><p>Each '
        "stage handles as much as it can. The rest waits in front of it, and the next "
        f'stage only gets what was handled.</p><ul>{"".join(items)}</ul></details>'
    )


def _formula(expression, labels: dict) -> str:
    """Rumus dengan nama input, × dan ÷, untuk dibaca manusia."""
    if _number(expression):
        return number(float(expression))
    words = [
        labels.get(token)
        or SIGNS.get(token)
        or (number(float(token)) if token[0].isdigit() else token)
        for token in TOKENS.findall(expression)
    ]
    text = " ".join(words).replace("( ", "(").replace(" )", ")").replace(" ,", ",")
    return re.sub(r"\b(min|max) \(", r"\1(", text)


def simulator_text(simulator) -> list:
    if not isinstance(simulator, dict):
        return []
    parts = [simulator.get("title")]
    for item in _list(simulator.get("inputs")):
        if isinstance(item, dict):
            parts += [item.get("label"), item.get("source")]
    for stage in _list(simulator.get("stages")):
        if isinstance(stage, dict):
            parts += [stage.get("label"), stage.get("overflow")]
    return [part for part in parts if isinstance(part, str)]


SIM_CORE = (
    "const simRun=(code,v)=>{const s=[];for(const t of code){const k=t[0];"
    "if(k==='num')s.push(t[1]);else if(k==='var')s.push(v[t[1]]);"
    "else if(k==='neg')s.push(-s.pop());"
    "else if(k==='min'||k==='max'){const a=s.splice(s.length-t[1]);s.push(Math[k](...a));}"
    "else{const b=s.pop(),a=s.pop();s.push(k==='+'?a+b:k==='-'?a-b:k==='*'?a*b:a/b);}}"
    "return s[0];};"
    "const simulate=(m,v)=>{let reach=v[m.arrivals],chain=1,maxIn=Infinity;"
    "const caps=[],facs=[],cands=[],stages=[];for(const st of m.stages){"
    "const f=simRun(st.factor,v),c=simRun(st.capacity,v),"
    "q=st.queue!==null?simRun(st.queue,v):null;"
    "chain*=f;cands.push(chain>0?c/chain:Infinity);maxIn=Math.min(maxIn,cands[cands.length-1]);"
    "const gets=reach*f,done=Math.min(gets,c),wait=gets-done;"
    "stages.push({gets,capacity:c,load:gets/c,waiting:wait,queue:q,"
    "fills_in:q!==null&&wait>0?q/wait:null});caps.push(c);facs.push(f);reach=done;}"
    "let maxOut=Infinity;caps.forEach((c,i)=>{let p=c;for(const f of facs.slice(i+1))p*=f;"
    "maxOut=Math.min(maxOut,p);});const jam=stages.findIndex(x=>x.waiting>0),"
    "limit=isFinite(maxIn)?cands.indexOf(maxIn):-1;return{stages,jam:jam<0?null:jam,"
    "limit:limit<0?null:limit,max_input:maxIn,max_output:maxOut,output:reach};};"
    "const num=x=>isNaN(x)?'?':!isFinite(x)?'no limit':x.toLocaleString('en-US',"
    "{maximumFractionDigits:Math.abs(x)>=100?0:Math.abs(x)>=10?1:2});"
    "const pct=x=>isFinite(x)?Math.round(x*100).toLocaleString('en-US')+'%':'?';"
    "const dur=(t,p)=>{const s=t*p;if(!isFinite(s))return'?';"
    "for(const[l,z,n]of[[120,1,'second'],[7200,60,'minute'],[172800,3600,'hour'],"
    "[Infinity,86400,'day']])if(s<l){const c=Math.round(s/z);"
    "return c.toLocaleString('en-US')+' '+n+(c===1?'':'s');}return'?';};"
    "const rate=(x,u)=>isFinite(x)?num(x)+' '+u:num(x);"
    "const names=a=>a.length<2?a[0]:a.slice(0,-1).join(', ')+' and '+a[a.length-1];"
    "const answer=(m,r)=>{const s=m.stages,jams=[];"
    "r.stages.forEach((x,i)=>{if(x.waiting>0)jams.push(i);});let t;"
    "if(!jams.length)t='Nothing waits with these values.';"
    "else{const st=s[jams[0]],x=r.stages[jams[0]];t='The jam is '+st.label+': it gets '+"
    "num(x.gets)+' '+st.unit+' per '+m.per+' but can handle '+num(x.capacity)+'.';"
    "if(jams.length>1)t+=' Work also waits at '+names(jams.slice(1).map(i=>s[i].label))+'.';}"
    "const by=r.limit!==null?', limited by '+s[r.limit].label:'';"
    "return t+' Max input with nothing waiting: '+rate(r.max_input,m.arrivals_unit)+by+"
    "'. Max output: '+rate(r.max_output,s[s.length-1].unit+' per '+m.per)+'.';};"
    "const stageTexts=(m,r,i)=>{const st=m.stages[i],x=r.stages[i],u=st.unit+' per '+m.per;"
    "let w='Nothing waits.';if(x.waiting>0){w=num(x.waiting)+' '+u+' wait.';"
    "if(x.fills_in!==null)w+=' The queue has room for '+num(x.queue)+' '+st.unit+"
    "' and is full after '+dur(x.fills_in,m.per_seconds)+'.';w+=' '+st.overflow;}"
    "const l=x.load;return{gets:'Gets '+num(x.gets)+' '+u+'.',"
    "cap:'Can handle '+num(x.capacity)+' '+u+'.',load:'Load '+pct(l),"
    "width:(isNaN(l)?0:Math.round(Math.min(l,1)*100))+'%',wait:w,jam:x.waiting>0};};"
)

SIM_DOM = (
    "for(const box of document.querySelectorAll('.sim')){"
    "const m=JSON.parse(box.querySelector('.model').textContent);"
    "const fields=[...box.querySelectorAll('input[data-id]')],"
    "reset=box.querySelector('.reset'),out=box.querySelector('.answer'),"
    "cards=[...box.querySelectorAll('.stage')];"
    "const read=f=>{const x=parseFloat(f.value);"
    "return isNaN(x)?parseFloat(f.defaultValue):Math.min(+f.max,Math.max(+f.min,x));};"
    "const update=()=>{const v={};for(const f of fields)v[f.dataset.id]=read(f);"
    "const r=simulate(m,v);out.textContent=answer(m,r);cards.forEach((card,i)=>{"
    "const t=stageTexts(m,r,i);card.classList.toggle('jam',t.jam);"
    "card.querySelector('.tag').hidden=!t.jam;"
    "for(const k of['gets','cap','load','wait'])card.querySelector('.'+k).textContent=t[k];"
    "card.querySelector('.meter span').style.width=t.width;});};"
    "for(const f of fields){f.disabled=false;f.addEventListener('input',update);"
    "f.addEventListener('change',()=>{f.value=read(f);update();});}"
    "reset.hidden=false;reset.addEventListener('click',()=>{"
    "for(const f of fields)f.value=f.defaultValue;update();});update();}"
)

SIM_SCRIPT = "(()=>{" + SIM_CORE + SIM_DOM + "})();"

STYLE = (
    ".sim{margin:18px 0;border:1px solid var(--border);border-radius:8px;"
    "padding:12px 14px}.sim figcaption{font-weight:600;margin:0}"
    ".sim .answer{background:var(--accent-soft);border-radius:6px;padding:8px 10px;"
    "margin:8px 0 12px}"
    ".sim .inputs{display:grid;grid-template-columns:repeat(auto-fill,"
    "minmax(min(13rem,100%),1fr));gap:10px 16px}"
    ".sim label{display:block;font-size:14px;font-weight:600}"
    ".sim .field{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;"
    "margin:4px 0 2px}"
    ".sim input{font:inherit;font-size:15px;width:7.5rem;max-width:100%;padding:3px 6px;"
    "border:1px solid var(--border);border-radius:6px;background:var(--surface);"
    "color:var(--text-1)}.sim input:focus-visible{outline:2px solid var(--accent)}"
    ".sim .unit{font-size:14px;color:var(--text-2)}"
    ".sim .reset{font:inherit;font-size:14px;margin:10px 0 0;padding:3px 14px;"
    "border:1px solid var(--border);border-radius:15px;background:var(--surface);"
    "color:var(--text-1);cursor:pointer}.sim .reset:focus-visible{outline:2px solid "
    "var(--accent)}"
    ".sim .stages{list-style:none;padding:0;margin:12px 0 0;display:grid;"
    "grid-template-columns:repeat(auto-fill,minmax(min(15rem,100%),1fr));gap:10px}"
    ".sim .stage{border:1px solid var(--border);border-left:4px solid var(--edge);"
    "border-radius:8px;padding:8px 12px;background:var(--panel)}"
    ".sim .stage.jam{border-color:var(--warn-line);background:var(--warn-soft)}"
    ".sim .stage p{margin:2px 0;font-size:14px}"
    ".sim .head{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 8px}"
    ".sim .tag{font-size:13px;font-weight:650;color:var(--warn);border:1px solid "
    "var(--warn-line);border-radius:10px;padding:0 8px}"
    ".sim .meter{height:8px;border-radius:4px;background:var(--border);margin:6px 0 2px;"
    "overflow:hidden}.sim .meter span{display:block;height:100%;background:var(--accent)}"
    ".sim .jam .meter span{background:var(--warn-line)}"
    ".sim .how{margin-top:12px;font-size:14px}.sim .how ul{padding-left:20px}"
    ".sim .how li span{display:block}"
    "@media print{.sim .reset{display:none}}"
)
