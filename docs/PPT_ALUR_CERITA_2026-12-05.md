# Alur cerita PPT sidang (diselaraskan dengan naskah, 5 Desember 2026)

Sumber kebenaran: `docs/thesis-latex-v2/Tesis.pdf`. Setiap angka di bawah berasal dari naskah.

⚠️ menandai catatan lama yang **bertentangan dengan keputusan terbaru di naskah**. PPT sebaiknya mengikuti naskah.

Urutan slide dikoreksi: penjelasan istilah dipindah ke **setelah RQ** dan sebelum metodologi, dan batasan dipindah ke **sebelum hasil**.

---

## 1. Judul
**Pengembangan Model Pengenalan Ekspresi Wajah Inklusif Adaptif Kecerahan Kulit untuk Wajah Berkulit Gelap dalam Video Tak Terkendali**

⚠️ Catatan lama menyarankan "Pendekatan … Berbasis Fairness pada Kelompok Kecerahan Citra". Judul itu sudah diganti dan disetujui. Agar tidak terkesan mengukur warna kulit secara langsung, cukup satu kalimat di slide istilah (slide 6): *kelompok dibentuk dari kecerahan piksel wajah (L\*) sebagai proksi, lalu diperiksa terhadap penilaian warna kulit skala Monk.*

Istilah "model" boleh dipakai, karena artefaknya memang model. Tetapi sebut sebagai **artefak DSRM yang mengadaptasi model terlatih**, bukan arsitektur atau teknik baru. Teknik adaptasinya (L2-SP) sudah dikenal di literatur.

## 2. Konteks (1 slide, singkat)
- Computer vision → FER: memperkirakan **ekspresi yang tampak** pada wajah, bukan emosi internal seseorang.
- Model FER terlatih seperti HSEmotion dilatih pada dataset acuan dari internet (AffectNet, RAF-DB).
- Visual: wajah → model → 7 ikon ekspresi (bisa diambil dari bagian kanan gambar arsitektur iterasi).

## 3. Konteks masalah: risiko bias AI
- **Kasus salah tangkap (ACLU):** ini sistem *face recognition*, bukan FER. Pakai sebagai contoh dampak bias AI, bukan bukti tentang FER.
- **Gender Shades (Buolamwini dan Gebru, 2018):** klasifikasi *gender*, bukan FER. Pesannya adalah **akurasi rata-rata menyembunyikan kesenjangan antarkelompok**, jadi evaluasi harus per kelompok.
- Animasi pemecahan dataset (1 → 2 → 4) boleh dipakai sebagai inspirasi. Tambahkan keterangan bahwa kategori di Gender Shades berbeda dari kelompok kecerahan di tesis ini.
- Satu visual per contoh, dengan sumber di bawahnya.

## 4. Eksplorasi awal: dari mana masalahnya ditemukan
Urutannya mengikuti §1.2 naskah:
1. **SLR penulis (ICISS 2026, terbit):** wajah berkulit gelap hanya sekitar 2% dari AffectNet, dan populasi berkulit gelap Asia Tenggara belum pernah dievaluasi.
2. ***Melanin-Aware*** (Purba dkk., 2025): CLAHE dinamis + ArcFace menaikkan akurasi **pengenalan identitas** wajah berkulit gelap hingga 17%. Belum diketahui apakah pendekatan ini membantu **ekspresi**.
3. **Observasi awal pada video Papua:** HSEmotion hanya 22,47% akurat pada 227 potongan, dan 18 wajah Netral diprediksi Marah.
   - Tampilkan **satu contoh terdokumentasi**: potongan tersensor, label anotator, prediksi, dan *confidence*.
   - Catatan jujur: angka ini dari masukan BGR yang belum diperbaiki, satu anotator, tanpa selang kepercayaan. Fungsinya sebagai motivasi, bukan bukti.
   - Sebut juga kemungkinan penyebab lain: pencahayaan, pose, ukuran wajah, blur.

## 5. Masalah dan RQ
**Dua masalah:**
1. Belum ada model FER yang disesuaikan untuk wajah berkulit gelap dalam video tak terkendali.
2. Belum ada cara yang andal untuk mengukur keadilan pada data tanpa label demografis.

**RQ utama (sesuai naskah):** *Bagaimana mengembangkan model FER inklusif yang adaptif terhadap kecerahan kulit agar kinerjanya pada wajah berkulit gelap dalam video tak terkendali meningkat dan kesenjangan antar-kelompok kecerahan berkurang, dibandingkan model FER terlatih yang dipakai apa adanya?*

⚠️ Rumusan RQ di catatan lama sudah diganti dengan rumusan di atas.

**Sub-RQ:**
- RQ1: kesenjangan garis dasar HSEmotion.
- RQ2: sumbangan komponen.
- RQ3: seberapa besar model inklusif meningkatkan kinerja dan mengurangi kesenjangan.

Sebut di slide bahwa RQ **tidak mengasumsikan** kesenjangan pasti berkurang, karena justru itu yang diuji.

## 6. Penjelasan istilah (definisi operasional, 1 slide)
| Istilah | Definisi dalam tesis | Rujukan |
|---|---|---|
| Pengembangan model (DSRM) | artefak dirancang, dievaluasi, dan diperbaiki berulang | Peffers dkk. 2007 |
| FER | memetakan citra wajah ke kelas ekspresi yang tampak | Li dan Deng (survei) |
| Inklusif, adaptif | dirancang untuk wajah berkulit gelap. Adaptif dalam dua arti: praproses mengikuti kecerahan tiap wajah, dan klasifier diadaptasi dari model terlatih ke data wajah berkulit gelap | (definisi tesis) |
| Kelompok kecerahan | skor L\* berbobot dari piksel wajah: Gelap, Gelap-Sedang, Gelap-Terang (semuanya berkulit gelap), diperiksa dengan skala Monk | Monk 2023 |
| Keadilan / kesenjangan | selisih akurasi Gelap dikurangi Gelap-Sedang (G), ditambah akurasi kelompok terburuk | Buolamwini 2018, Sagawa 2020 |
| Video tak terkendali | rekaman yang tidak dibuat untuk analisis wajah (pose, cahaya, oklusi tidak diatur) | Dhall dkk. 2012, Li dan Deng |

## 7. Tinjauan pustaka: SLR dan rujukan kunci
- **SLR:** PRISMA 2020, basis data SciSpace dan PubMed, 924 rekaman, lalu 20 studi. Hasilnya enam kategori intervensi dan tiga kesenjangan. Diagram PRISMA bisa dibuat dari angka ini (angka per tahap penyaringan perlu diambil dari paper SLR).
- ***Melanin-Aware*** (CLAHE dinamis): tunjukkan `figures/ilustrasi/clahe_sebelum_sesudah.pdf`. Tekankan bahwa aslinya untuk **identitas**, dan tesis ini mengujinya untuk **ekspresi**.
- **Adaptasi model terlatih (L2-SP):** satu baris, karena ini kunci model final.
- **Titik-fitur wajah:** ⚠️ **bukan bagian dari model yang diuji**. Titik-fitur hanya alat bantu visual saat pelabelan ulang iterasi 1, dan ditampilkan di demo. Cukup satu baris, atau pindahkan ke slide cadangan.

## 8. Desain metodologi: DSRM
| Aktivitas | Isi |
|---|---|
| Identifikasi masalah | SLR dan observasi awal |
| Tujuan solusi | kinerja naik dan kesenjangan turun pada wajah berkulit gelap |
| Desain dan pengembangan | 3 iterasi: (1) CLAHE + ArcFace + LR, (2) data, label, dan validasi diperbaiki, (3) fitur ekspresi + kepala HSEmotion diadaptasi |
| Demonstrasi | demo pembacaan ekspresi langsung (slide 15) |
| Evaluasi | label mayoritas 6 anotator, validasi silang yang memisahkan orang yang sama, *bootstrap* 73 jendela, McNemar |
| Komunikasi | SLR ICISS 2026 (terbit), naskah tesis. Paper *face recognition* masih dalam proses, sebut terpisah dan bukan sebagai bukti validasi tesis ini |

- **Domain space:** FER pada video acara masyarakat di Papua, wajah berkulit gelap, tanpa label demografis.
- **Solution space:** model inklusif (praproses + representasi beku + klasifier) beserta prosedur evaluasi.

**Anotasi.** ⚠️ Koreksi catatan lama, platform yang benar per kegiatan:
- Iterasi 1, label utama: 1 anotator memakai alat web lokal yang menampilkan prediksi HSEmotion.
- Iterasi 1, uji pelabelan ulang: Label Studio, 1 anotator kedua.
- Iterasi 1, titik-fitur: CVAT, 64 gambar.
- **Iterasi 2 dan 3: alat anotasi daring buatan sendiri**, dengan 6 anotator, tanpa prediksi model, ditambah penilaian Monk.
  - Kriteria anotator: bersedia, menyetujui kerahasiaan, membaca petunjuk berbahasa Indonesia, punya perangkat, dan tidak terlibat dalam penelitian.
  - Tidak ada adjudikasi. Label acuannya adalah **mayoritas yang jelas** (358 dari 670 potongan).
  - Keterbatasan: alpha 0,28, dan semua anotator berasal dari luar Papua.

Visual: tabel DSRM (Tabel III.1) dan gambar arsitektur iterasi 1 sampai 3 (komponen oranye adalah yang diubah).

## 9. Metode
- **Diagram data:** pakai baris atas gambar arsitektur iterasi 2 (video → frame setiap 2 detik → SCRFD dan saring kualitas → 670 potongan → anotasi → skor L\* → evaluasi). Gambar ini sudah ada di naskah.
- **Tools dan parameter yang benar-benar dipakai:**
  - SCRFD 640 dengan bantalan 20%;
  - CLAHE kanal L\*, ubin 8×8, batas klip 1,5 sampai 3,5;
  - HSEmotion `enet_b0_8_best_vgaf` dengan masukan RGB, fitur 1.280 dimensi;
  - ArcFace `w600k_r50`;
  - kepala diadaptasi dengan L2-SP, λ = 0,1 (dipilih dengan validasi silang bersarang).
- **Perbedaan model:** cukup grid 2×3 (Gambar III.10): tanpa atau dengan CLAHE × HSEmotion / ArcFace + LR / kepala HSEmotion diadaptasi.
- **Definisi keadilan operasional:** apakah G mengecil dan akurasi kelompok terburuk naik dibanding HSEmotion pada potongan yang sama.
- **Statistik data:** tampilkan jumlah per kelompok (Gelap 185, Gelap-Sedang 149, Gelap-Terang 24) dan per kelas (Senang 128, Netral 90, Sedih 41, Terkejut 41, Marah 34, Jijik 12, Takut 12). Jangan hanya menampilkan total.

## 10. Batasan (sebelum hasil)
- Bukan *face recognition* atau pengenalan identitas, tidak menyimpulkan sebab-akibat, dan tidak mewakili masyarakat Papua secara umum (hanya 2 rekaman).
- Ketiga kelompok berkulit gelap. **Kulit terang tidak diuji.**
- Dataset tidak dipublikasikan karena syarat izin.
- ⚠️ **RAF-DB tidak dipakai** di tesis (file atribut tidak tersedia). Kalau disebut, letakkan di kerja lanjutan.

## 11. Hasil: apakah menjawab RQ?
⚠️ Catatan lama mengusulkan selisih macro-F1 sebagai metrik utama. Naskah memakai **dua ukuran utama**:
- **untuk keadilan:** kesenjangan akurasi G;
- **untuk pengembangan model:** akurasi keseluruhan dan akurasi kelompok terburuk.

F1 makro, laju salah dibaca Marah, dan matriks kebingungan adalah pendukung. ECE, konsistensi temporal, dan cross-dataset tidak dipakai, jadi letakkan di kerja lanjutan.

**Slide 11a, RQ1 (garis dasar, iterasi 2):**
- HSEmotion: Gelap 0,384, Gelap-Sedang 0,456, Gelap-Terang 0,500.
- G = −0,073 (SK −0,163 sampai 0,035), arahnya konsisten tetapi belum dapat disimpulkan.
- Kesalahan terbesar: **Marah berlebihan**, 24,4% potongan bukan Marah (28,9% di kelompok Gelap).

**Slide 11b, perjalanan iterasi** (Tabel IV "Perbandingan ketiga iterasi"):
- Iterasi 1: G = 0,386, tetapi tidak bertahan setelah data dan label diperbaiki.
- Iterasi 2: model inklusif-ArcFace gagal (0,335), karena fitur identitas tidak merekam ekspresi.

**Slide 11c, RQ3 (iterasi 3, hasil utama):**
- Akurasi **0,439 → 0,567** (+0,128, SK 0,067 sampai 0,187, p = 0,00002; tetap signifikan setelah koreksi Holm).
- Kelompok **Gelap 0,389 → 0,508** (+0,119, signifikan).
- Bertahan lintas rekaman, dan pada potongan berkesepakatan tinggi.
- Salah dibaca Marah 25,0% → 7,7%, tetapi Marah yang dikenali turun 23 → 9 dari 34.
- **G tidak mengecil** (−0,123). Group DRO juga tidak mengecilkannya.
- **Konteks:** kesepakatan antar-manusia hanya 0,598, dan paling rendah di Gelap (0,554). Sebagian kesenjangan berasal dari sulitnya menilai wajah di kelompok itu.
- Visual: grafik `it3_akurasi_kelompok`, dan grafik batang manusia dibanding model per kelompok.

**Slide 11d, RQ2 (sumbangan komponen):**
- Adaptasi kepala +0,092, CLAHE +0,036 (belum signifikan).
- Klasifier dari nol hanya 0,453 sampai 0,458.
- Ketidakpastian dihitung dengan *bootstrap* atas 73 jendela waktu, karena potongan dari video yang sama tidak independen.

## 12. Kontribusi
1. **Model inklusif-ekspresi:** lebih akurat daripada HSEmotion di semua kelompok, termasuk kelompok terburuk.
2. **Alat anotasi daring + prosedur evaluasi keadilan** untuk data tanpa label demografis.
3. **Sistem demonstrasi** yang menjalankan model secara langsung.
4. **Temuan:** kesimpulan keadilan dapat berbalik ketika data, label, dan validasi diperbaiki.

Jangan menulis "fairness berhasil". Yang berhasil adalah kinerja, termasuk kelompok terburuk, sedangkan kesenjangan belum.

## 13. Kesimpulan
- **Bagian 1 RQ (kinerja):** berhasil (+0,128 keseluruhan, +0,119 kelompok terburuk).
- **Bagian 2 RQ (kesenjangan):** belum berhasil. G tidak mengecil, karena semua kelompok naik bersama. Penjelasan yang didukung data: manusia juga paling sulit sepakat pada kelompok Gelap.
- Pisahkan dalam slide: **temuan**, **keterbatasan** (dua rekaman, n = 24 di Gelap-Terang, desain dipilih setelah iterasi 2, anotator dari luar Papua), dan **kerja lanjutan**.

## 14. Implikasi
- **Implikasi terkuat:** model FER harus dievaluasi per kelompok sebelum dipakai, dan adaptasi model terlatih lebih aman daripada melatih ulang dari nol pada data kecil.
- Contoh penerapan (pendidikan, rekap respons acara) hanya sebagai **potensi**. FER dari wajah tidak memastikan emosi, diagnosis, atau antusiasme. Ekspresi bisa disengaja dan bergantung pada konteks.
- Sensor tambahan (multimodal) berada di luar lingkup.

## 15. Demo dan deployment
**Alur** (Gambar III.23, contoh nyata dari mesin demo):
1. Kamera atau video di peramban.
2. Frame JPEG diproses di memori dan tidak disimpan.
3. SCRFD.
4. Pelacak bergaya SORT (Bewley dkk. 2016): IoU minimal 0,2, wajah boleh hilang sampai 6 frame, diakui setelah 3 kali terlihat.
5. Re-identifikasi ArcFace (30 detik, ambang 0,55).
6. Model inklusif-ekspresi + 3 pembanding.
7. **Ringkasan per wajah: satu prediksi per detik** (prediksi terakhir dalam detik itu). Ini aturan rancangan sendiri, tanpa rujukan jurnal, jadi sebut apa adanya.

**Deployment yang sudah berjalan:**
- VPS, container Docker `fer-demo:5`, 1,5 CPU dan 1,5 GiB memori, tanpa GPU.
- Root filesystem *read-only*, model di-mount *read-only*.
- Hanya bisa diakses lewat Caddy dengan login (`fer.103-150-191-108.sslip.io`).
- Satu sesi per pengguna.

⚠️ **Di VPS, re-identifikasi wajah dimatikan (`--no-reid`)**. Fitur "wajah kembali" hanya aktif saat demo dijalankan lokal (`run_local.command`). Pilih salah satu: sebut ini di slide, atau aktifkan re-ID di VPS sebelum sidang.

- Demo menunjukkan implementasi, **bukan bukti akurasi atau keadilan**. Bukti ada di slide 11.
- Pakai wajah tersensor, dan jangan tampilkan rekaman penuh.
