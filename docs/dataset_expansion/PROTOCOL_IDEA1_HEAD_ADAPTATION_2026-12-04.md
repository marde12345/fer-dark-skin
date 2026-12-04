# Protokol ide 1: adaptasi kepala HSEmotion (4 Desember 2026)

Protokol ini ditulis **sebelum** analisis dijalankan. Hasilnya belum masuk naskah. Penulis akan melihat hasilnya dulu, lalu memutuskan apakah hasil ini masuk naskah.

## Pertanyaan
Apakah kepala klasifikasi HSEmotion yang diadaptasi ke data Papua, dengan masukan CLAHE dinamis, lebih akurat daripada HSEmotion apa adanya?

## Model kandidat (satu kandidat utama)
**Model inklusif-adaptasi**:
1. CLAHE dinamis pada potongan BGR (`apply_strategy_b_clahe`).
2. Ubah ke RGB, lalu praproses HSEmotion.
3. Ambil fitur 1.280 dimensi (`onnx::Gemm_952`), tanpa normalisasi L2, karena kepala asli bekerja pada fitur mentah.
4. Kepala linear 7 kelas, dimulai dari bobot asli HSEmotion (`classifier.0.weight` dan `classifier.0.bias`) dengan baris *Contempt* dibuang.

Pelatihan kepala memakai fungsi tujuan berikut:
- *cross-entropy* rata-rata, tanpa bobot kelas, ditambah
- (λ/2) · ‖θ − θ₀‖², dengan θ₀ adalah bobot dan bias asli HSEmotion.

Optimasinya L-BFGS dari θ₀.

## Pemilihan λ
- Grid: λ ∈ {0,001, 0,01, 0,1, 1, 10}.
- λ dipilih dengan validasi silang dalam: `StratifiedGroupKFold` 4 lipatan di dalam setiap lipatan latih, dengan kelompok yang sama, dan kriteria akurasi keseluruhan.
- Lipatan uji luar tidak pernah dipakai untuk memilih λ.

## Evaluasi (sama dengan iterasi 2 dan 3)
- 358 potongan berlabel mayoritas.
- Validasi silang luar 5 lipatan `StratifiedGroupKFold`, dengan kelompok identitas digabung jendela 60 detik dan *seed* 20261203, sama seperti iterasi 3.
- SK 95% dari *bootstrap* atas 73 jendela waktu.

## Pembanding
1. **HSEmotion 7 kelas** (pembanding utama): HSEmotion apa adanya, tetapi prediksi diambil sebagai argmax atas 7 kelas tanpa *Contempt*. Pembanding ini memisahkan kenaikan dari adaptasi dari kenaikan karena *Contempt* dibuang.
2. HSEmotion apa adanya (8 kelas), seperti di naskah.
3. Komponen tanpa CLAHE: kepala yang diadaptasi dengan cara sama pada fitur potongan asli.
4. Model inklusif-ekspresi (iterasi 3), dari prediksi tersimpan.

## Kriteria (ditetapkan di muka)
- **Utama:** akurasi keseluruhan model inklusif-adaptasi lebih tinggi daripada HSEmotion 7 kelas, dengan uji McNemar eksak p < 0,05.
- **Sekunder** (dilaporkan apa pun hasilnya):
  - perubahan kesenjangan G dan SK-nya;
  - akurasi kelompok terburuk;
  - F1 makro;
  - salah dibaca Marah, serta presisi, recall, dan F1 Marah.
- **Kepekaan:**
  - Lintas rekaman: latih pada satu rekaman (λ dipilih di dalamnya), uji pada rekaman lain, untuk kedua arah.
  - Subset kesepakatan tinggi: label mayoritas dari paling sedikit tiga anotator.

Semua hasil dilaporkan, termasuk bila kriteria utama tidak terpenuhi.

## Berkas
- Skrip: `docs/dataset_expansion/evaluate_head_adaptation_2026-12-04.py`
- Keluaran: `model_eval_head_adaptation/` di folder data terbatas (menolak menimpa).

## Penyimpangan protokol (dicatat sebelum hasil apa pun dilihat)
Pada jalan pertama, uji lintas rekaman gagal sebelum ada keluaran. Di dalam satu rekaman, kelompok identitas yang digabung jendela waktu hanya tersisa 2, sehingga validasi silang dalam 4 lipatan untuk memilih λ tidak bisa dibuat.

Khusus uji lintas rekaman, λ kini dipilih dengan validasi silang dalam yang kelompoknya adalah jendela waktu 60 detik di dalam rekaman latih. Rekaman uji tetap tidak pernah dipakai. Analisis utama tidak berubah.
