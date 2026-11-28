# Báo cáo Bài tập lớn – Xử lý ảnh và Thị giác máy tính (121036)

Template LaTeX theo "Hướng dẫn Bài tập lớn" (Mục 10 – Cấu trúc báo cáo). Biên dịch bằng **XeLaTeX**.

## Cấu trúc

```
report/
├── main.tex            # THÔNG TIN NHÓM (sửa ở đây) + thứ tự các mục
├── preamble.tex        # font, lề, header/footer, định dạng, macro \todo \hinhanh
├── references.bib      # tài liệu tham khảo (IEEE, tối thiểu 5 nguồn)
├── sections/           # 00 trang bìa, 01–11 các mục theo đề
├── figures/            # ảnh (logo.png = logo trang bìa, tùy chọn)
├── .latexmkrc          # cấu hình latexmk (xelatex + bibtex)
└── .vscode/settings.json   # cấu hình LaTeX Workshop
```

## Cài đặt (TinyTeX)

```bash
tlmgr install latexmk tex-gyre fontspec fancyhdr titlesec enumitem booktabs multirow \
  caption setspace microtype xurl bookmark hyperref geometry ieeetran float xcolor
```
(gói đã có sẽ được bỏ qua; nếu thiếu gói nào khi build, `tlmgr install <tên gói>`.)

## Build

- **VS Code + LaTeX Workshop:** mở thư mục `report/` (hoặc chép `.vscode/settings.json`
  vào `.vscode/` ở gốc repo), mở `main.tex` → lưu file là tự build. Recipe: `latexmk (xelatex)`.
- **Terminal:** `cd report && latexmk` → PDF ở `build/main.pdf`.

## Cách cập nhật

| Việc cần làm | Sửa ở đâu |
|---|---|
| Đề tài, nhóm, GVHD, thành viên, ngày | khối "THÔNG TIN NHÓM" trong `main.tex` |
| Bật/tắt mục lục | `\showtoctrue` / `\showtocfalse` trong `main.tex` |
| Nội dung từng mục | `sections/NN_*.tex` (mỗi file đầu có `% !TEX root = ../main.tex`) |
| Chèn ảnh | bỏ file vào `figures/`, dùng `\hinhanh{0.8\linewidth}{ten_file.png}` |
| Trích dẫn | thêm mục vào `references.bib`, dùng `\cite{khoa}` trong câu |
| Phần chưa viết | `\todo{...}` (chữ đỏ). Trước khi nộp tìm `todo` và xóa hết |

`\hinhanh` hiện khung đỏ "Thiếu ảnh" khi file chưa có, nên build không bị gãy.

## Lưu ý định dạng

Đề **không quy định** font/lề/giãn dòng; template dùng: A4, lề trái 3 cm / phải 2 cm / trên-dưới 2.5 cm,
Times-like 12 pt, giãn dòng 1.2. Đổi trong `preamble.tex` nếu giảng viên yêu cầu khác.
Header theo đề: *Xử lý ảnh và Thị giác máy tính (121036)* (trái) – *Trường ĐH GTVT TP. Hồ Chí Minh* (phải).
Giới hạn 6–15 trang chỉ tính phần văn bản (không tính hình, bảng) → tự kiểm tra khi gần hoàn thiện.
