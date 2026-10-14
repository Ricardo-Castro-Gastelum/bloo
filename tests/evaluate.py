#!/usr/bin/env python3
"""Evaluación de la capa de intenciones de BLOO.

Mide la exactitud de la capa simbólica (reglas) contra un conjunto de frases
etiquetadas a mano (`dataset.jsonl`). Es el artefacto que respalda la parte
"inteligente" del trabajo: cuantifica qué tan bien el asistente entiende.

Uso:
    python tests/evaluate.py            # sólo reglas (rápido, determinista)
    python tests/evaluate.py --with-llm # incluye el respaldo del LLM local
    python tests/evaluate.py --errors   # muestra sólo los errores
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

# Permite ejecutar el script directamente (python tests/evaluate.py).
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bloo import nlu  # noqa: E402


def predict_rules(text: str) -> str:
    normalized = nlu.normalize(text)
    query, _ = nlu.strip_wakeword(normalized)
    intent = nlu.classify_rules(query)
    return intent.name if intent else "unknown"


def predict_hybrid(text: str) -> str:
    intent = nlu.interpret(text)
    return intent.name


def load_dataset(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("//"):
            rows.append(json.loads(line))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Evalúa las intenciones de BLOO")
    parser.add_argument("--with-llm", action="store_true",
                        help="usa también el respaldo del LLM local")
    parser.add_argument("--dataset", default=str(Path(__file__).with_name("dataset.jsonl")))
    parser.add_argument("--errors", action="store_true", help="muestra sólo los fallos")
    args = parser.parse_args()

    rows = load_dataset(Path(args.dataset))
    predictor = predict_hybrid if args.with_llm else predict_rules

    total = len(rows)
    correct = 0
    per_intent: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [aciertos, total]
    errors: list[tuple[str, str, str]] = []

    for row in rows:
        expected = row["intent"]
        predicted = predictor(row["text"])
        per_intent[expected][1] += 1
        if predicted == expected:
            correct += 1
            per_intent[expected][0] += 1
        else:
            errors.append((row["text"], expected, predicted))

    accuracy = correct / total if total else 0.0
    mode = "híbrida (reglas + LLM)" if args.with_llm else "simbólica (sólo reglas)"

    print("=" * 62)
    print(f" Evaluación de intenciones de BLOO · capa {mode}")
    print("=" * 62)
    print(f" Frases evaluadas : {total}")
    print(f" Aciertos         : {correct}")
    print(f" Exactitud        : {accuracy:.1%}")
    print("-" * 62)
    print(f" {'Intención':<24}{'Aciertos':>12}{'Exactitud':>14}")
    print("-" * 62)
    for intent in sorted(per_intent):
        hits, count = per_intent[intent]
        print(f" {intent:<24}{f'{hits}/{count}':>12}{hits / count:>13.0%}")
    print("=" * 62)

    if errors:
        print(f"\n Errores ({len(errors)}):")
        for text, expected, predicted in errors:
            print(f"   · {text!r}: esperaba «{expected}», obtuve «{predicted}»")
    elif not args.errors:
        print("\n ¡Sin errores! Todas las frases se clasificaron correctamente.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
