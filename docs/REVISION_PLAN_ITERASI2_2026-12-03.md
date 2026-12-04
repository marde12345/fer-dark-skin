# Rencana revisi naskah: dua iterasi DSRM (3 Desember 2026)

Naskah: `docs/thesis-latex-v2/`. Cadangan sebelum revisi: `docs/_backup_2026-12-03_pre_iteration2/`.

## Keputusan penulis yang sudah diambil
1. Data perluasan dengan label banyak anotator menjadi hasil utama. Eksperimen 135 potongan tetap ditulis
   lengkap sebagai iterasi 1.
2. Bingkai metodologi: DSRM (Peffers dkk., 2007) dengan dua iterasi. Evaluasi iterasi 1 memicu langkah mundur
   untuk mencari akar masalah, lalu desain dan evaluasi ulang (iterasi 2).
3. Bug input BGR ke HSEmotion dilaporkan terbuka sebagai temuan evaluasi iterasi 2. Semua angka HSEmotion
   dihitung ulang dengan RGB, termasuk 135 potongan.
4. Kondisi RGB menjadi hasil utama. BGR dilaporkan sebagai analisis sensitivitas.
5. A11 dikeluarkan setelah review (median 2 detik per wajah, kesepakatan 17%, 61% Sedih).

## Alur DSRM yang akan ditulis
| Aktivitas | Iterasi 1 | Iterasi 2 |
|---|---|---|
| Masalah | Netral sering dibaca Marah, akurasi timpang | Hasil iterasi 1 bergantung pada satu anotator dan sampel kecil |
| Tujuan | Ukur gap, uji CLAHE dan ArcFace + LR | Ukur ulang dengan data lebih besar, label lebih andal, evaluasi lebih ketat |
| Desain | 227 potongan, 1 video, 1 anotator, 135 dievaluasi | 670 potongan, 2 video, 5 anotator, alat anotasi daring, penilaian Monk |
| Demonstrasi | Pipeline dan demo | Sama, ditambah alat anotasi daring |
| Evaluasi | Gap +0,353 (Rendah lebih baik), CLAHE nihil, ArcFace gap kecil | Gap terbalik dan tidak signifikan, CLAHE nihil (RGB), ArcFace lebih buruk |
| Akar masalah yang ditemukan | | Label satu anotator, proksi kecerahan belum tervalidasi, kebocoran identitas di validasi silang, input BGR |

## Angka utama (sumber berkas)
Iterasi 1, RGB (`reports/rgb_rerun_135/results.json`), 135 potongan, reproduksi BGR cocok 135 dari 135:
- HSEmotion RGB: Gelap 0,494, Gelap-Sedang 0,109, gap 0,386 (0,235 s.d. 0,559)
- CLAHE RGB: gap 0,330, perubahan -0,055 (-0,151 s.d. 0,022), McNemar p = 0,73
- Netral dibaca Marah (RGB): 5 dari 55 dan 16 dari 21

Iterasi 2 (`data/expansion_annotation_720_2026-12-03/collected_2026-12-03_2350/`), anotator A01, A02, A03, A20,
A21, A31 (A11 dikeluarkan), 2.160 label, 358 dari 670 potongan dengan mayoritas jelas (Rendah 185, Sedang 149, Tinggi 24):
- Kesepakatan: alpha ekspresi 0,28 (0,25 s.d. 0,31), setara antarkelompok. Alpha Monk 0,68 (0,64 s.d. 0,71),
  turun dari 0,80 karena A21 menilai rata-rata sekitar 2 poin lebih gelap (urutan konsisten, skala bergeser)
- Monk rata-rata: Rendah 7,7, Sedang 5,6, Tinggi 4,7
- HSEmotion RGB: 0,384 / 0,456 / 0,500, keseluruhan 0,422, gap -0,073 (-0,163 s.d. 0,035)
- CLAHE RGB: 0,384 / 0,450 / 0,417, gap -0,066, perubahan +0,007 (-0,079 s.d. 0,082), McNemar p = 0,78
- ArcFace + LR (kelompok identitas): 0,259 / 0,416 / 0,167, keseluruhan 0,318, gap -0,157 (-0,303 s.d. -0,015),
  lebih buruk dari HSEmotion RGB (McNemar 90 dibanding 53, p = 0,003)
- Netral dibaca Marah, HSEmotion RGB: 13 dari 47 (Rendah), 8 dari 37 (Sedang)
- BGR (sensitivitas): HSEmotion gap -0,128 (-0,229 s.d. -0,014), CLAHE perubahan +0,067 (-0,005 s.d. 0,136)
- Snapshot pertama (5 anotator, 22.45 WIB) tetap tersimpan di `collected_2026-12-03/` sebagai arsip

## Perubahan per bab
- **Abstrak (ID dan EN)**: tulis ulang mengikuti dua iterasi dan hasil utama iterasi 2.
- **Bab I**: rumusan masalah menyebut dua iterasi, RQ memakai rumusan dua bagian yang dipetakan ke RQ1 sampai RQ3,
  dijawab di iterasi 2 dengan iterasi 1 sebagai pembanding. Ringkasan metodologi dan evaluasi diperbarui.
  Batas: hapus "satu rekaman" menjadi "dua rekaman".
- **Bab II**: tambah DSRM (Peffers dkk., 2007, belum ada di bibliografi), Krippendorff's alpha, skala Monk.
- **Bab III**: ganti "bukan DSR / studi kasus terinstrumentasi" dengan DSRM dua iterasi. Bagian baru: data
  perluasan, pengecualian tokoh publik dan wajah dalam foto, alat anotasi daring dan protokol, aturan label
  mayoritas, kontrol kualitas anotator, validasi silang berkelompok identitas, input RGB.
  Protokol A dan B lama menjadi iterasi 1.
- **Bab IV**: struktur baru: (1) hasil iterasi 1 ringkas dengan angka RGB, (2) evaluasi iterasi 1 dan akar masalah,
  (3) hasil iterasi 2 per RQ, (4) perbandingan kedua iterasi, (5) sensitivitas BGR.
- **Bab V**: jawaban RQ dari iterasi 2, ditambah pelajaran dari siklus DSRM.
- **Lampiran**: tabel BGR lama, detail anotasi, analisis kesepakatan.

## Hal yang harus ditulis hati-hati
- Gap iterasi 2 searah literatur tetapi selang kepercayaannya memuat nol. Tidak boleh ditulis "terbukti".
- Kecerahan Tinggi hanya 19 potongan berlabel mayoritas.
- Anotasi masih berjalan. Angka dibekukan pada snapshot 3 Desember 2026 pukul 22.45 WIB, kecuali penulis
  memutuskan mengambil ulang.
- Monk dinilai dari gambar yang sama, jadi bisa terpengaruh pencahayaan.

## Status (4 Desember 2026)
- Selesai: Bab III dan Bab IV (kompilasi bersih, 106 halaman). SK di atas sudah memakai jendela 60 detik dengan fps
  per video yang benar (25 dan 29,97). Hasil dengan fps salah disimpan sebagai *_superseded_fps25.
- Belum: Bab I, Bab V, Abstrak (ID dan EN), Bab II (DSRM, Krippendorff, Monk), Lampiran, PPT.

## Revisi review penulis (4 Desember 2026)
- Kondisi keempat CLAHE + ArcFace + LR di kedua iterasi. Iterasi 1 (`reports/clahe_arcface_135/`): 0,528 / 0,391,
  keseluruhan 0,481, G 0,137 (-0,012 s.d. 0,327), lebih akurat dari ArcFace (p = 0,021). Iterasi 2
  (`model_eval_clahe_arcface/`): 0,265 / 0,430 / 0,292, keseluruhan 0,335, G -0,165 (-0,308 s.d. -0,023), tidak lebih
  baik dari ArcFace (p = 0,47), lebih buruk dari HSEmotion (p = 0,014).
- Titik-fitur (CVAT) dibingkai sebagai cabang desain iterasi 1 yang dihentikan.
- Akar masalah keenam: prediksi HSEmotion terlihat saat pelabelan putaran 1 (alat web lokal, sekitar 45 menit).
- Bab III: bagian 5W1H keempat kegiatan anotasi, ketentuan anotator, gambar Label Studio dan CVAT (wajah ditutup,
  `figures/src/mask_platform_screenshots.py`), gambar alat anotasi dengan wajah skematik dan akun contoh
  (`figures/src/make_annotation_tool_screens.py`).
- Bab I masih menulis bahwa kombinasi CLAHE dengan ArcFace tidak dievaluasi. Harus diubah saat Bab I direvisi.

## Revisi review penulis kedua (4 Desember 2026)
- Anotator iterasi 1: putaran 1 dan putaran 2 dua orang berbeda, keduanya bukan penulis. Titik-fitur CVAT oleh penulis.
- 5W1H diganti uraian deskriptif tanpa tanggal (Bab III, bagian Kegiatan Anotasi).
- Ilustrasi wajah asli ditampilkan dengan garis hitam di mata (`figures/src/censor_eyes.py`, keluaran `figures/sensor/`):
  frame sumber, potongan dan titik kunci, titik-fitur terperiksa, Label Studio, CVAT. Diagram arsitektur alat anotasi
  (`figures/src/make_annotation_architecture.py`).
- Kriteria, ketentuan, dan profil agregat anotator iterasi 2 (6 orang, semuanya jarang atau tidak pernah berinteraksi
  dengan masyarakat Papua, 5 dari Jawa).
- Bab I ditulis ulang mengikuti Bab III dan IV: RQ dua bagian, RQ3 mencakup gabungan CLAHE dan ArcFace, tujuan ketiga
  (prosedur evaluasi), kebaruan tiga butir. Rumusan RQ revisi perlu dikonfirmasi ulang ke pembimbing.
- Belum: Bab II, Bab V, Abstrak, Lampiran, PPT.

## Revisi review penulis ketiga (4 Desember 2026)
- RQ dan tujuan berpusat pada model inklusif (CLAHE dinamis + ArcFace + LR). RQ1 garis dasar HSEmotion, RQ2 sumbangan
  komponen (CLAHE dinamis dengan HSEmotion, ArcFace dengan LR), RQ3 model inklusif. Tujuan empat butir yang terukur.
- Istilah "CLAHE adaptif" diganti "CLAHE dinamis" di semua berkas. Protokol A = "evaluasi lima kelas",
  Protokol B = "uji pelabelan ulang". Judul bab dan subbab tanpa kata "dan" (kecuali judul bab baku templat).
- Ilustrasi berantai III.2 (`figures/src/make_method_illustrations.py`, keluaran `figures/ilustrasi/`), skor kecerahan,
  rantai data iterasi 2, arsitektur empat kondisi. Wajah bertitik-fitur diblur di area mata, wajah lain garis hitam
  (`figures/src/sensor_util.py`). Tangkapan layar alat anotasi memakai potongan asli tersensor (`figures/sensor/pool/`).
- Ketentuan anotator iterasi 1: putaran 2 dari instruksi Label Studio, putaran 1 belum tercatat (penanda konfirmasi).
- Informasi imbalan, akun tanpa imbalan, dan tanggal di III.12 dihapus.

## Revisi review penulis keempat dan kelima (4 Desember 2026)
- Aturan gambar permanen: warna dasar, tanpa bingkai, rasio gambar asli (tidak gepeng), keterangan satu kalimat pendek,
  tanpa label masukan/keluaran. Aturan kalimat: tidak ada kalimat dua sampai empat kata sebelum titik.
- Uji model garis dasar lain: FER+ dan dua rilis HSEmotion (`docs/dataset_expansion/evaluate_alt_baselines_2026-12-04.py`).
  Model inklusif kalah dari semua, termasuk FER+. HSEmotion vgaf tetap garis dasar utama.
- Salah dibaca Marah: HSEmotion 24,4%, model inklusif 1,9% (selisih 0,225, SK 0,175 s.d. 0,275), tetapi recall Marah
  model inklusif hanya 3 dari 34 (HSEmotion 23). Dilaporkan sebagai pertukaran, bukan perbaikan umum.
- Grafik hasil iterasi 2 (`figures/src/make_results_it2.py`): akurasi per kelompok, matriks kebingungan, salah Marah.
- Subbab Demonstrasi Sistem (Bab III) dengan diagram demo; rujukan SORT ditambahkan.
- Gambar hasil (distribusi label dua putaran, Ambigu per status titik-fitur, galat Ridge) dipindah ke Bab IV.
- Ide iterasi 3 (belum dijalankan): fitur dari model ekspresi (lapisan akhir HSEmotion) + CLAHE dinamis + LR.

## Revisi review penulis keenam (4 Desember 2026)
- Iterasi 3 eksploratif dijalankan, BELUM ditulis di naskah (`docs/dataset_expansion/evaluate_iteration3_2026-12-04.py`,
  hasil `collected_2026-12-03_2350/model_eval_iteration3/`). Model inklusif v2 (CLAHE dinamis + fitur HSEmotion 1280 + LR):
  akurasi 0,458 (HSEmotion 0,422, selisih +0,036, SK -0,034 s.d. 0,114), Gelap 0,405, F1 makro 0,312, salah Marah 13,0%
  (selisih -0,114, SK 0,058 s.d. 0,176), Gelap 12,0%, recall Marah 8 dari 34, gap -0,118 (tidak signifikan).
- Laju salah dibaca Marah masuk naskah sebagai ukuran pendukung (Bab III, dicatat sebagai tambahan setelah hasil awal),
  RQ3 dan tujuan 3 menyebut kesalahan merugikan beserta biayanya. RQ tidak diubah agar "terlihat berhasil".
- Diagram arsitektur empat kondisi dan demo tanpa kotak. Tabel duplikat Bab IV digabung (iterasi 1 RGB, iterasi 2).
  Judul tabel singkat, detail dipindah ke catatan kecil di bawah tabel.

## Revisi review penulis ketujuh (4 Desember 2026)
- Iterasi 3 ditulis di naskah: Bab III (Akar Masalah Iterasi 2, Desain Ulang Iterasi 3, tabel DSRM tiga kolom), Bab IV
  (bagian Iterasi 3 RQ3 Model Inklusif v2 dengan tabel dan dua grafik, perbandingan ketiga iterasi, pembahasan,
  keterbatasan), Bab I (RQ utama memakai "representasi wajah yang dibekukan", tiga iterasi, tujuan, kebaruan).
  RQ1 dan RQ2 dijawab iterasi 2, RQ3 dijawab iterasi 3. Keterbatasan: desain v2 dipilih setelah hasil iterasi 2 pada
  data yang sama.
- Peran CLAHE di v2: gap -0,176 -> -0,118 (perubahan 0,058, SK -0,025 s.d. 0,137), Gelap +0,038 (tidak signifikan).
- Gambar III.10 diganti menjadi tabel desain 2 x 3 (praproses x klasifier). Subbab Demonstrasi dipindah ke akhir Bab III.
- Belum: Bab II (isi), Bab V, Abstrak, Lampiran, PPT. Demo belum memakai model inklusif v2.

## Revisi review penulis kedelapan (4 Desember 2026)
- Nama model: "model inklusif v1/v2" diganti "model inklusif-ArcFace" dan "model inklusif-ekspresi" di seluruh bab,
  tabel, dan gambar.
- Tabel III.1 DSRM: kolom "Tahap awal (SLR)" dengan komunikasi makalah konferensi ICISS 2026. Komunikasi iterasi 2
  dan 3 menjadi "Naskah tesis". Rujukan lengkap makalah SLR belum ada (\needsconfirmation di Bab II dan III).
- Bab II: bagian SLR pendahulu, representasi fitur ekspresi, skala Monk dan Krippendorff, posisi tesis tiga kelompok.
- Bab V ditulis ulang untuk tiga iterasi (RQ1/RQ2 iterasi 2, RQ3 iterasi 3).
- Lampiran: parameter dan perintah iterasi 2-3, isian anotasi daring, kamus data prediksi, dua caption dipersingkat,
  putaran pertama dinyatakan menampilkan prediksi HSEmotion.
- Demo (tools/expression_monitor): model inklusif-ekspresi dipasang (inclusive.py, checkpoint gitignored dari
  build_inclusive_expression_demo_2026-12-04.py), HSEmotion demo diperbaiki ke RGB. 55 tes lulus. Cek: fitur live =
  fitur evaluasi (selisih 0,0), HSEmotion live = RGB iterasi 2 pada 40/40 potongan.
- Belum: PPT, Abstrak.

## Revisi review penulis kesembilan (4 Desember 2026)
- SLR dirujuk: aza2026slr (ICISS 2026, IEEE, hlm. 1-6, DOI 10.1109/ICISS71466.2026.11715420, metadata Crossref).
  Abstrak tidak tersedia di Crossref, sehingga temuan SLR belum dirangkum di Bab II.
- Demo di VPS: fer-demo:4 (backup /srv/backups/deploy/pre-fer-demo-20261204-031305, fer-demo:3 untuk rollback).
  Skrip: docs/deployment/fer-demo/deploy.sh <tag>, lokal: tools/expression_monitor/run_local.sh [port].
- Aturan gambar: 15 grafik figures/naskah dan 3 diagram titik-fitur jadi hitam/abu-abu tanpa bingkai; skrip kini
  menulis ke thesis-latex-v2. Label algoritma "Masukan:" -> "Data:". Satu caption Lampiran dipersingkat.
  Backup: docs/_backup_2026-12-04_naskah_colour/.

## Revisi review penulis kesepuluh (4 Desember 2026)
- Judul baru (config.tex): "Pengembangan Model Pengenalan Ekspresi Wajah Inklusif untuk Kelompok Kecerahan Kulit Gelap
  dalam Video Tak Terkendali" / "Development of an Inclusive Facial Expression Recognition Model for Dark
  Skin-Brightness Groups in Uncontrolled Video". Perlu konfirmasi pembimbing.
- Bab V dan Bab IV: efek CLAHE di model inklusif-ekspresi ditulis kuantitatif (gap +0,058, Gelap +0,038, SK tetap).
- Bab II: bagian baru "Pengenalan Ekspresi Wajah pada Video Tak Terkendali" (dhall2012afew, diverifikasi Crossref).
- Gambar baru: arsitektur iterasi 1, 2, 3 dengan ikon Font Awesome Free (make_iteration_architecture.py), dan
  CLAHE sebelum/sesudah pada tiga potongan Gelap dengan mata disensor (make_clahe_illustration.py).
  fig_pipeline lama diganti arsitektur iterasi 1.

## Revisi review penulis kesebelas (4 Desember 2026)
- Demo: garis ArcFace datar adalah temuan (embedding identitas), dicatat di Bab III Demonstrasi dan README demo.
- Perbaikan sesuai docs/REVIEW_NASKAH_SENIOR_2026-12-04.md (lihat tabel status di sana). Klaim RQ3 dikoreksi:
  model inklusif-ekspresi setara HSEmotion; pengurangan salah Marah dicapai juga oleh HSEmotion dengan ambang
  disesuaikan (titik operasi 50 prediksi Marah). Bab II ditambah temuan SLR dan 4 rujukan.
- Backup bab sebelum revisi: $CLAUDE_JOB_DIR/tmp/rev11_*.
- Judul diganti lagi (4 Des): Pengembangan Model Pengenalan Ekspresi Wajah Inklusif Adaptif Kecerahan Kulit untuk Wajah Berkulit Gelap dalam Video Tak Terkendali.
- Need confirmation ditutup (fps 2 diverifikasi dari rekaman), judul approved, review putaran kedua di docs/REVIEW_NASKAH_SENIOR_2026-12-04.md.

## Revisi penulis (4 Desember 2026, malam): iterasi 3 diganti
- Model inklusif-ekspresi kini = CLAHE dinamis + fitur mentah HSEmotion + kepala HSEmotion yang diadaptasi
  (protokol PROTOCOL_IDEA1_HEAD_ADAPTATION, lambda via nested CV = 0,1). Akurasi 0,567 vs HSEmotion 7 kelas 0,439
  (p < 0,001), Gelap 0,508 vs 0,389, lintas rekaman bertahan, G tidak mengecil. Versi LR-dari-nol dan Group DRO
  disebut singkat. Bab I-V, abstrak, Lampiran, 4 gambar, demo lokal (inclusive.py + checkpoint npz) diperbarui.
- Tanggal pengesahan 4 Desember 2026; izin rekaman tanpa "melalui dosen pembimbing"; Pernyataan AI opsi (b).
- Diagram alur iterasi 1-3 (sorot tahap yang berubah), 31 kalimat kualitatif diberi angka, rujukan L2-SP, review putaran ketiga.

## Revisi review penulis (4 Desember 2026, dini hari 5 Des)
- Pernyataan AI muat satu halaman (tabular kecil, jarak dikurangi).
- Abstrak diringkas: latar belakang, masalah, metode, evaluasi, kontribusi (509 kata ID, 571 EN; juknis 500-800).
- Bab I: rumusan masalah dibuka dari SLR dan Melanin-Aware; RQ utama dibuat umum ("bagaimana mengembangkan...");
  tujuan dimulai dari pengembangan (model, alat anotasi, demo), analisis di akhir.
- Gambar arsitektur iterasi 1-3 dibuat ulang bergaya pipeline (gambar nyata tersensor, blok CNN 3D, ikon kelas,
  grafik evaluasi berangka); komponen yang dikembangkan atau diubah berwarna oranye.

## Revisi review penulis (5 Desember 2026)
- Demo VPS: fer-demo:5 (model inklusif-ekspresi kepala diadaptasi), 401 tanpa login.
- Gambar III.23 (demo) bergaya pipeline, contoh dari menjalankan engine.Session asli 20 detik pesta_babi (wajah
  tersensor); panah gambar arsitektur iterasi tidak lagi menabrak judul; tema biru untuk 15 grafik naskah dan
  diagram titik-fitur.
- Todo 1-6: dua ukuran utama (G keadilan, akurasi pengembangan), definisi adaptif dua arti, batas manusia 0,598
  (Gelap 0,554, Gelap-Sedang 0,616, Gelap-Terang 0,738; human_agreement_ceiling_2026-12-04.py), angka AffectNet
  HSEmotion 64,57%, subbab Adaptasi Model Terlatih (Yosinski 2014, Kornblith 2019, L2-SP), kalimat Holm, tabel
  semua varian iterasi 3 di Lampiran, uji pelabelan ulang + perancu adegan + titik-fitur dipindah ke Lampiran C baru.
  Daftar Lampiran diperbaiki ("Protokol Anotasi").
- Kata Pengantar: terima kasih anotator, pemberi izin rekaman, keluarga dan Dartika Anie Marian. Ketersediaan kode di Lampiran A. Overfull 0.
