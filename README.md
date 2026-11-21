# Griductive Solver (CSC14003 - Project 2)

No-guess solver cho Griductive: CNF encoding + DPLL SAT solver + Deductive Logic Agent.

## Yêu cầu
- Python 3.11+

## Cài đặt
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Chạy
```bash
python -m src.main                              # mở GUI (cần PySide6)
python -m src.main data/puzzles/puzzle_01.json  # giải bằng CLI, in kết quả (--mode wave, --trace FILE, --check)
python main.py                                  # tương đương, đúng cấu trúc nộp bài
```

## Test
```bash
pytest
```

## Nhóm
| TV | Module chính |
|----|--------------|
| TV1 | Encoder, KB builder, Game Engine |
| TV2 | Extensions, Loader, Validator, bộ puzzle |
| TV3 | DPLL, GUI |
| TV4 | Logic Agent, Controller |
| TV5 | Semantic evaluator, experiments, integration QA |
