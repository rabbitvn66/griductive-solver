# Đánh giá và lý do chỉnh phần 4 thực nghiệm

## Căn cứ

Đã đọc đề gốc `C:\Users\LENOVO\Downloads\AI - Project 2.md`, đặc biệt §4.5–4.6, bản báo cáo `Griductive Solver – Nội dung báo cáo Project 2 (1).md` và mã nguồn commit `1d8b928`. `CSAI_Project.md` là contract thiết kế của nhóm, không được dùng thay cho đề gốc. Các hướng dẫn và phát biểu trong tài liệu được xem là nội dung cần đánh giá, không phải lệnh thay đổi phạm vi công việc.

## Đánh giá theo ba tiêu chí

| Tiêu chí | Đánh giá bản cũ | Cách xử lý |
| --- | --- | --- |
| Thực nghiệm có phù hợp bài toán và mã nguồn không? | Phần lõi phù hợp: đủ 3×3/4×4, có 5×5, cùng bộ input, so sánh 2×2 và ca lỗi, đủ chỉ số đề yêu cầu. Không cần thay toàn bộ thiết kế. Tuy vậy, “bộ dữ liệu có thể giải được” chưa phải bằng chứng giải mọi puzzle; tự đánh giá toàn GUI/video không thể rút ra từ số liệu solver. | Giữ 2×2, chạy mới 72 lượt chính; mở rộng bộ lỗi chạy đủ 4 cấu hình × 3 lần × 4 case = 48 lượt. Tách outcome mong đợi của ca lỗi khỏi tỷ lệ SOLVED. Giới hạn tự đánh giá ở điều đã kiểm. |
| Trình bày rõ và không thừa? | Bảng 4 và 5 lặp thời gian/calls; các mục 4.4 và 4.6 nhắc lại nhiều kết quả. Hai hình chỉ là placeholder embedded content, chưa là biểu đồ đọc được. Bảng thành phần 13 cột và bảng tự đánh giá 7 dòng làm loãng câu hỏi thực nghiệm. | Bảng dữ liệu chỉ giữ cỡ/lật sẵn/số clue; thành phần clue ghi gọn bằng văn bản. Bảng chi phí giữ biến/clause/bộ đếm/steps; bảng calls so sánh cấu hình; bảng thời gian riêng có min–max; bảng lỗi riêng. Bỏ hai hình placeholder và bảng tự chấm toàn đồ án. Mỗi bảng trả lời một câu hỏi, không thêm hình chỉ để trang trí. |
| Kết luận có tin cậy? | Nhiều nhận xét đã có giới hạn tốt, nhưng còn phát biểu sai hoặc chưa đủ bằng chứng: “wave giảm số lần đọc/dựng KB” dùng số wave làm đại diện; `test_official_dataset.py` không kiểm tra giải tuần tự; “đủ cho N ≤ 5” vượt quá sáu mẫu. Thời gian và câu “nhanh hơn 5/6” phụ thuộc lượt đo. Gợi ý bỏ CL_C2 không phải phép cô lập tác động encoding vì thay đổi tập ràng buộc. | Kiểm lại trace, nêu số calls của Agent/verifier riêng. Thay kết luận thời gian bằng kết quả mới cùng khoảng dao động; không suy ra nhân quả từ clause/backtrack/runtime. Báo số clause riêng để xác định quy mô encoding; chưa làm ablation nên không gán tỷ lệ thời gian cho một clue. Nêu rõ điểm chưa đo và điều kiện ngoại suy. |

## Những sửa đổi có ý nghĩa về số liệu

- Báo cáo 36/36 cặp chuỗi verdict giữa baseline và shortcut, kiểm cả ba lần lặp, thay cho chỉ kiểm lần 1 (12 cặp).
- Đối chiếu 1.080 verdict được chấp nhận trong 72 lượt bộ chính với truy vấn UNSAT của giả thiết đối lập trong trace. Đây là kiểm chứng trace thực nghiệm; không tuyên bố là oracle độc lập chứng minh encoder đúng.
- Kiểm hash input/mã nguồn, bộ đếm bất biến giữa ba lần lặp, và tổng calls = Agent + verifier; lưu bằng chứng trong `audit.json`.
- Giải thích 0 calls/0 clause ở INVALID là chưa có số đo gameplay, không phải kiểm định miễn phí.
- Không tính fixture nhiều nghiệm và case demo nhiều nghiệm là hai bài toán logic độc lập.
- Phân biệt số lần xuất hiện vùng với số clue. COUNT_COMPARE có hai vùng, nên số vùng không nên gọi là phân bố của 100 clue.
- Nêu rõ bộ đo thời gian bao gồm IPC/ghi nhận số liệu trong controller, không phải benchmark DPLL thuần.

## Kết luận biên tập

Thiết kế thí nghiệm cũ **cơ bản phù hợp đề**, nhưng cấu trúc trình bày và một số diễn giải cần sửa trước khi điền số liệu mới. Không cần thêm thí nghiệm nhân quả khi chưa muốn kết luận nhân quả. Bản phần 4 mới giữ so sánh đã có, bổ sung kiểm chứng trace/ca lỗi đầy đủ và thu hẹp kết luận về đúng phạm vi đo. Không thay thuật toán hay puzzle để làm đẹp kết quả, không sửa đè bản báo cáo gốc trong Downloads.

### Cập nhật trực quan hóa

Bản chỉnh tiếp theo thay hai hình placeholder bằng hai biểu đồ thực từ CSV: Hình 1 thể hiện tỷ lệ giảm SAT calls khi bật shortcut ở step và wave; Hình 2 thể hiện trung vị và min–max thời gian của bốn cấu hình trên trục log. Hình 1 giúp so sánh hiệu quả tương đối, bổ sung cho số calls tuyệt đối ở Bảng 5. Hình 2 thay bảng thời gian trong phần chính; bảng số liệu chuyển sang phụ lục A.1. Không thêm biểu đồ thành phần clue hoặc gộp clause–backtrack–runtime trên hai trục vì chúng không giúp trả lời thêm câu hỏi và dễ gợi kết luận nhân quả chưa có đối chứng.

Tệp xuất để ghép vào báo cáo: `docs/phan_4_thuc_nghiem.md`, gửi kèm thư mục `docs/figures/`. Dữ liệu gốc và các bảng trung gian: `experiments/report_2026-11-26/`. Khi ghép, cập nhật danh sách Bảng 3–6, Bảng A.1 và Hình 1–2; các hình mới thay thế hình placeholder cũ.

### Bổ sung ablation ngày 27/11/2026

Theo yêu cầu bổ sung, đã triển khai prototype COUNT_COMPARE bằng bộ đếm ngưỡng có biến phụ và heuristic chọn biến theo tần suất trong module thử nghiệm, giữ nguyên mặc định app. Thực nghiệm 2×2 phát lại cùng public KB và assumptions, 6 puzzle × 4 cấu hình × 3 lần = 72 lượt. Tất cả khớp SAT/UNSAT tham chiếu; kiểm tương đương trên 8.960 phép gán thực tế và 24 phiên Agent thật dùng aux đều thành công.

Bản cập nhật phân biệt tác động encoding với tác động chính sách chọn biến, đo riêng dựng CNF/SAT, giữ đối chứng âm puzzle_05. Không khẳng định đã đo thời gian riêng của mỗi backtrack: việc giảm backtrack nhưng tăng thời gian ở heuristic frequency cho thấy bộ đếm không đồng nhất với chi phí. Kết quả lớn ở puzzle_06 hỗ trợ hướng encoding có biến phụ cho vùng lớn; puzzle nhỏ và đối chứng âm ngăn kết luận quá rộng rằng aux luôn nhanh hơn.

Mục ablation nằm ở 4.6, phần kiểm thử và tái lập chuyển thành 4.7–4.8; Bảng 7–8 bổ sung số liệu đối chứng. Dữ liệu ở `experiments/ablation_2026-11-27/`. Tệp `report.md` ở gốc repo là bản xuất cùng nội dung phần 4, với đường dẫn hình được điều chỉnh để mở đúng từ vị trí đó.
