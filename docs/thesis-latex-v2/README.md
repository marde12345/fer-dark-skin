# Naskah tesis FER dalam templat baru (versi 2)

Dibuat 2 Desember 2026 dari `docs/thesis-latex/` (versi 1, tidak diubah) ke dalam templat
`docs/_templates/Thesis_sord` (templat ITB, preamble dan format halaman depan). Isi bab, gambar,
daftar pustaka, dan teks halaman depan berasal dari naskah versi 1.

Kompilasi (XeLaTeX + biber):

    xelatex Tesis && biber Tesis && xelatex Tesis && xelatex Tesis

Catatan:
- Versi ini adalah versi bersih: penanda tinjauan dan catatan konfirmasi tidak ditampilkan.
- Sitasi memakai gaya templat (biblatex-chicago author-date) dengan `natbib=true`, sehingga `\citep` dan `\citet` tetap berlaku.
- Algoritma ditulis ulang ke sintaks `algpseudocode` yang dipakai templat.
- Lembar pengesahan belum bertanda tangan.
