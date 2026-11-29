### Bước 5. Chạy thực nghiệm

Thực hiện từ thư mục gốc repository, sau khi kích hoạt `.venv`. Các lệnh dưới đây viết trên một dòng để chạy trực tiếp trong PowerShell; không dùng dấu `\` để nối dòng.

**a. Chạy bộ puzzle chính thức**

```powershell
python -m src.verification.experiments --repeats 3 --timeout 60 --output experiments/report_2026-11-26/main
```

Trong đó:

- `--repeats 3`: lặp mỗi cặp puzzle/cấu hình ba lần.
- `--timeout 60`: giới hạn 60 giây cho toàn bộ mỗi case, gồm khởi tạo tiến trình, kiểm định và giải. Mỗi case chạy trong một tiến trình riêng.
- `--output experiments/report_2026-11-26/main`: lưu kết quả bộ chính vào thư mục dùng trong phần 4 của báo cáo. Đây là tham số xuất kết quả; runner không mặc định dùng thư mục này.

Khi không truyền danh sách puzzle, runner lấy sáu file trong `data/puzzles/`. Bốn cấu hình là `baseline/step`, `shortcut/step`, `baseline/wave` và `shortcut/wave`. Tổng số lượt bộ chính là **6 × 4 × 3 = 72**. Hai case demo lỗi không nằm trong danh sách mặc định này.

Số liệu gồm số biến chính/phụ, số clause CNF, SAT calls của Agent và verifier, decisions, propagations, backtracks, số verdict được chấp nhận, số reveal wave, thời gian và outcome. Số biến/clause lấy cực đại trên các public KB, gồm cả KB cuối. Các bộ đếm SAT không tính kiểm định trước chơi. Báo cáo thời gian giải dùng `solve_runtime_ms`; `runtime_ms` gồm cả khởi tạo process và kiểm định, còn `validation_ms` ghi thời gian nạp/kiểm định trong worker.

**b. Chạy các ca không giải được hoặc bị từ chối**

```powershell
python -m src.verification.experiments tests/fixtures/puzzle_07_unsolvable.json tests/fixtures/puzzle_08_notunique.json data/demo_errors/demo_error_01_multiple_solutions.json data/demo_errors/demo_error_02_false_clue.json --repeats 3 --timeout 60 --output experiments/report_2026-11-26/failures
```

Bộ bổ sung có **4 × 4 × 3 = 48 lượt**, lưu riêng để phân biệt STUCK/INVALID với kết quả bộ chính. Runner giữ cả failure và timeout nếu phát sinh, không loại khỏi CSV.

**c. Chạy ablation encoding và chính sách chọn biến**

```powershell
python tools/run_ablation.py
python tools/summarize_ablation.py
```

Script `run_ablation.py` kiểm tra tương đương COUNT_COMPARE bằng biến phụ, ghi public KB/assumptions từ `baseline/step`, rồi phát lại cùng workload cho **direct/aux × first/frequency**. Script hiện đặt sẵn ba lần lặp và timeout 60 giây cho mỗi replay, tổng **6 × 2 × 2 × 3 = 72 lượt**, xuất vào `experiments/ablation_2026-11-27/`; không nhận các tùy chọn `--repeats`, `--timeout`, `--output` như runner chính.

Ablation đo riêng `build_ms`, `sat_ms` và `wall_ms`, kèm clause, biến phụ, số query và các bộ đếm DPLL. `MATCH` nghĩa toàn bộ SAT/UNSAT khớp tham chiếu, không phải một lượt Auto Solve mới. Thời gian replay loại khởi tạo process và kiểm định, không so trực tiếp với thời gian controller của bộ chính. Hai bộ chạy chính/bổ sung có 120 lượt; ablation có 72 lượt riêng, không gộp thành 192 lượt SOLVED. Các phiên Agent dùng aux kiểm tra tích hợp được lưu riêng ở `live_auxiliary_checks.json` trong lần đánh giá; tệp này không do `run_ablation.py` tự sinh.

**d. Tổng hợp số liệu, vẽ hình và kiểm thử**

```powershell
python tools/analyze_report_experiments.py
python tools/plot_report_experiments.py
python -m pytest -q -p no:cacheprovider
```

Chạy lần lượt, tránh chạy test hoặc benchmark khác đồng thời khi đang đo thời gian. Script phân tích đọc cả bộ chính và bộ bổ sung, kiểm hash và đối chiếu trace; script vẽ chỉ đọc CSV đã có. Script vẽ cần Python có `matplotlib`, có thể dùng môi trường riêng. Các script tổng hợp hiện tham chiếu các thư mục cố định nêu trên. Lệnh pytest in kết quả ra terminal, không tự lưu `pytest.txt`; các log pytest trong gói báo cáo là bản ghi đã lưu của những lượt kiểm thử tương ứng.

**e. Các tệp kết quả**

| Bộ dữ liệu | Vị trí | Tệp và mục đích |
| --- | --- | --- |
| Bộ chính | `experiments/report_2026-11-26/main/` | `results.csv`: từng case; `summary.json`: tổng hợp theo cấu hình; `manifest.json`: môi trường, input/source SHA-256, tham số và định nghĩa chỉ số; `traces/`: trace và kết quả của từng case |
| Ca bổ sung | `experiments/report_2026-11-26/failures/` | Cùng cấu trúc bộ chính, giữ cả kết quả STUCK/INVALID và các outcome khác nếu phát sinh |
| Phân tích bộ chính/bổ sung | `experiments/report_2026-11-26/` | `audit.json`: kiểm hash và trace; `table_*.md`: các bảng tổng hợp |
| Ablation | `experiments/ablation_2026-11-27/` | `results.csv`, `manifest.json`, `*_workload.json`, `projection_checks.json`; sau bước tổng hợp có `audit.json`, `summary_all.md`, `factorial_puzzle06.md`, `full_table.md` |
| Biểu đồ | `docs/figures/` | Hình PNG/SVG/PDF và CSV chứa số liệu dùng vẽ |

Runner **không tự tạo `run.log`**. Nếu muốn vừa chạy bộ chính vừa lưu nhật ký console, thay lệnh ở bước a bằng:

```powershell
New-Item -ItemType Directory -Force experiments/report_2026-11-26/main | Out-Null
python -u -m src.verification.experiments --repeats 3 --timeout 60 --output experiments/report_2026-11-26/main 2>&1 | Tee-Object -FilePath experiments/report_2026-11-26/main/run.log
```

Các thư mục ngày 26/11 và 27/11 tương ứng hai đợt đo được trình bày trong phần 4. `experiments/latest` vẫn là thư mục xuất mặc định của runner chính, nhưng không phải nguồn số liệu của bản báo cáo này. Khi tái lập, đối chiếu manifest với mã nguồn/input đã đo; thời gian trên máy khác có thể thay đổi.
