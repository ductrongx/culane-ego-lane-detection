# latexmk: luôn dùng XeLaTeX + BibTeX (IEEEtran.bst).
# LaTeX Workshop mặc định chạy `latexmk -pdf` (cờ này ghi đè $pdf_mode),
# nên ta gán cả $pdflatex = xelatex để dù bị ép -pdf vẫn build bằng XeLaTeX.
$pdf_mode   = 5;       # xelatex -> xdv -> pdf
$bibtex_use = 2;       # tự chạy bibtex, xóa .bbl khi `latexmk -C`
$out_dir    = 'build'; # bị -outdir của LaTeX Workshop ghi đè nếu có (không sao)
$xelatex    = 'xelatex -synctex=1 -interaction=nonstopmode -file-line-error %O %S';
$pdflatex   = 'xelatex -synctex=1 -interaction=nonstopmode -file-line-error %O %S';
