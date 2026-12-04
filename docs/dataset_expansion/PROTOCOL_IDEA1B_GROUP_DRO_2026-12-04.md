# Protokol ide 1b: adaptasi kepala yang mengutamakan kelompok terburuk (4 Desember 2026)

Protokol ini ditulis **sebelum** analisis dijalankan, sebagai lanjutan dari `PROTOCOL_IDEA1_HEAD_ADAPTATION_2026-12-04.md`. Hasilnya belum masuk naskah.

## Pertanyaan
Model inklusif-adaptasi (ide 1) menaikkan akurasi semua kelompok, tetapi kesenjangan G tidak mengecil. Apakah pelatihan yang mengutamakan kelompok dengan kerugian terbesar dapat mengecilkan G?

## Model kandidat (satu kandidat)
**Model inklusif-adaptasi-DRO.** Langkahnya sama persis dengan model inklusif-adaptasi:
- CLAHE dinamis, RGB, dan fitur mentah 1.280 dimensi HSEmotion;
- kepala 7 kelas yang dimulai dari bobot asli HSEmotion.

Perbedaannya hanya pada fungsi tujuan pelatihan kepala:

(1/η) · log Σ_g exp(η · L_g) + (λ/2) · ‖θ − θ₀‖²

- L_g adalah *cross-entropy* rata-rata pada kelompok kecerahan g (Gelap, Gelap-Sedang, dan Gelap-Terang), di dalam data latih.
- Bagian pertama adalah bentuk halus dari kerugian kelompok terburuk (*Group DRO*, Sagawa dkk. 2020). Semakin besar η, semakin dekat ke kerugian kelompok terburuk.
- Optimasinya L-BFGS dari θ₀.

## Pemilihan hiperparameter
- Grid: λ ∈ {0,001, 0,01, 0,1, 1, 10} dan η ∈ {1, 10}.
- Pemilihan memakai validasi silang dalam `StratifiedGroupKFold` 4 lipatan di dalam setiap lipatan latih, dengan kelompok yang sama seperti ide 1.
- Kriteria dalam: akurasi kelompok terburuk di antara Gelap dan Gelap-Sedang, yaitu dua kelompok yang membentuk G. Gelap-Terang terlalu kecil untuk dipakai di lipatan dalam.
- Bila ada seri, dipilih λ terbesar, lalu η terkecil.

## Evaluasi
Sama dengan ide 1: lipatan luar dan *seed* yang sama, SK dari *bootstrap* atas 73 jendela, uji lintas rekaman (λ dan η dipilih per jendela waktu di rekaman latih), dan subset kesepakatan tinggi.

## Kriteria (ditetapkan di muka)
- **Utama:** ΔG = G(DRO) − G(model inklusif-adaptasi) > 0, dengan SK 95% yang tidak memuat nol. G bernilai negatif, sehingga ΔG > 0 berarti kesenjangan mengecil.
- **Sekunder:**
  - akurasi kelompok terburuk;
  - akurasi keseluruhan dibanding model inklusif-adaptasi (McNemar) dan dibanding HSEmotion 7 kelas (McNemar);
  - F1 makro;
  - metrik Marah.

Semua hasil dilaporkan, termasuk bila kriteria utama tidak terpenuhi.

## Berkas
- Skrip: `docs/dataset_expansion/evaluate_group_dro_2026-12-04.py`
- Keluaran: `model_eval_group_dro/` di folder data terbatas (menolak menimpa).
