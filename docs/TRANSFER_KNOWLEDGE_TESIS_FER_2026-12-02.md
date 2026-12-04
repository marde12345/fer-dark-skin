# Transfer knowledge: tesis FER Marde Fasma'ul Aza (status 2 Desember 2026)

Dokumen ini merangkum seluruh konteks tesis, dari judul sampai demo dan simulasi, untuk diberikan ke asisten AI lain. Semua angka diambil dari berkas hasil di repositori `FER-Dataset`. Kalau ada yang bertentangan dengan naskah, **naskah dan berkas hasil yang menjadi acuan**.

---

## 0. Aturan main yang harus dipatuhi asisten berikutnya
1. **Jangan mempublikasikan dataset atau wajah yang bisa dikenali.** Izin rekaman (diurus pembimbing) mensyaratkan dataset tidak dipublikasikan.
2. **Jangan mengubah RQ, angka hasil, atau klaim tanpa persetujuan penulis.** Hasil RQ1 sampai RQ3 sudah final dan dihitung ulang dari prediksi tersimpan.
3. **Nama prodi** selalu **"Program Studi Magister Informatika"** (Inggris: *Master's Program in Informatics*), bukan "Magister Smart System".
4. **Istilah sumber data:** jangan menyebut rekaman sebagai "dokumenter".
5. **Gaya tulis naskah dan slide:** tanpa tanda pisah (em/en dash) dan tanpa titik koma di prosa.
6. **Jangan mengklaim warna kulit** berdasarkan skor piksel saja (lihat bagian 9).
7. **Jangan overengineering.** Fokus pada fairness pengenalan ekspresi wajah Papua.
8. **Tidak ada commit** ke git kecuali penulis meminta.

---

## 1. Identitas tesis
| | |
|---|---|
| **Judul (resmi)** | Pengembangan Pendekatan Pengenalan Ekspresi Wajah Berbasis Fairness pada Kelompok Kecerahan Kulit dalam Video Tak Terkendali (diganti 2 Desember 2026) |
| **Judul bahasa Inggris** | Development of a Fairness-Based Facial Expression Recognition Approach for Skin-Brightness Groups in Uncontrolled Video |
| **Penulis** | Marde Fasma'ul Aza, NIM 23524301 |
| **Program** | Program Studi Magister Informatika, Sekolah Teknik Elektro dan Informatika, Institut Teknologi Bandung |
| **Pembimbing** | Dr. Fadhil Hidayat, S.Kom., M.T. (NIP. 41277005011) |
| **Tanggal pengesahan (tercetak)** | 26 November 2026 |
| **Status** | Seminar hasil sudah dilaksanakan 1 Desember 2026. Menuju sidang |

---

## 2. Latar belakang dan titik awal
- Sistem analisis wajah tidak selalu bekerja sama baik untuk semua kelompok. Konteksnya adalah NIST FRVT Part 3 (189 algoritma, sebagian besar menunjukkan perbedaan antar-kelompok demografis) dan Gender Shades (akurasi rata-rata menutupi kesalahan tinggi pada subkelompok berkulit gelap). Keduanya tentang identitas dan gender, bukan ekspresi.
- **Titik awal tesis adalah penelitian kelompok riset yang sama**, Purba dkk. (2025), *Melanin-Aware and ArcFace Methods in Facial Recognition for Dark-Skinned Individuals*, Jurnal Sistem Cerdas 8(3), 375 sampai 386, DOI 10.37396/jsc.v8i3.587. Ada juga tesis Purba (2025), *Framework Sistem Pengenalan Wajah untuk Individu Kulit Gelap*, Magister Informatika ITB.
  - **Tugasnya pengenalan identitas**, bukan ekspresi.
  - **Data:** sekitar 1.000 sampel wajah berkulit gelap dari komunitas Papua untuk latih, dan 100 untuk uji.
  - **Melanin-aware:** skor kecerahan berbobot L_w = 0,2·rata-rata + 0,3·median + 0,5·rata-rata wilayah tengah pada kanal L (LAB). Batas klip CLAHE dipilih per kategori warna kulit (6 kategori), dengan ubin 16×16. Rancangan aslinya juga menyebut normalisasi cahaya, gamma, filter bilateral, unsharp masking, dan NIR, tetapi bagian implementasinya hanya menyebut skor lalu kategori lalu CLAHE.
  - **Hasil:** akurasi naik hingga 17% dibanding tanpa praproses dan 7% dibanding CLAHE agresif, TAR 88,15% menjadi 93,33% pada FAR 1e-2. Di tesisnya, kenaikan terbesar pada kelompok Very Dark (+17,0% dibanding tanpa praproses, +11,3% dibanding CLAHE standar).
  - **Nilai clip per kategori tidak dilaporkan**, jadi versi aslinya tidak bisa direplikasi dari naskah.
- **Pertanyaan yang diangkat tesis ini:** apakah persoalan dan solusi yang sama berlaku pada **pengenalan ekspresi wajah (FER)**?
- **Kelanjutan dari Purba:** skor kecerahan berbobot yang sama dipakai untuk pengelompokan dan untuk CLAHE adaptif (RQ2). ArcFace dipakai sebagai pengekstrak fitur untuk klasifier ekspresi (RQ3).

---

## 3. Pertanyaan penelitian (teks naskah)
- **Pertanyaan utama:** sejauh mana kinerja model FER terlatih berbeda antar-kelompok kecerahan kulit (sebagai proksi, bukan ukuran etnis atau pigmentasi) pada potongan wajah dari satu rekaman video, dan apakah CLAHE atau klasifier alternatif (ArcFace dengan Regresi Logistik) mengubah perbedaan tersebut?
- **RQ1, kesenjangan dasar:** berapa besar perbedaan kinerja HSEmotion antara kelompok Gelap dan Gelap-Sedang pada 135 potongan wajah, dan pola kesalahan apa yang dominan?
- **RQ2, praproses kontras:** apakah CLAHE adaptif berbasis skor kecerahan berbobot, yang mengikuti skema Melanin-Aware (Purba dkk., 2025), mengubah besar perbedaan itu dibandingkan HSEmotion pada potongan asli, pada sampel yang sama?
- **RQ3, klasifier alternatif:** pada subset lima kelas yang sama, apakah ArcFace dengan Regresi Logistik dan HSEmotion berbeda dalam besar perbedaan kinerja antar-kelompok? Kombinasi CLAHE dengan ArcFace tidak dievaluasi.
- **RQ2 dan RQ3 bersifat retrospektif:** prediksinya sudah ada sebelum RQ ditulis.

---

## 4. Desain metodologi
- **Desain:** studi kasus terinstrumentasi atau perbandingan terkontrol. Tiga kondisi model dijalankan pada **potongan wajah yang persis sama** dan dinilai terhadap label manual yang sama. **Bukan Design Science Research**, karena tidak membangun artefak dalam siklus desain.
- **Protokol A (studi utama):** 135 potongan, label putaran 1, 5 kelas. Menjawab RQ1 sampai RQ3.
- **Protokol B (sensitivitas):** pelabelan ulang putaran 2 (EXP-012). Tidak menggantikan Protokol A.

### Arsitektur empat lapis (Bab III subbab Arsitektur dan Algoritma)
1. **Data:** frame sampel dari rekaman, deteksi wajah InsightFace (buffalo_l, SCRFD 640×640), potongan dengan bantalan 20%.
2. **Kelompok:** skor kecerahan berbobot, lalu kelompok kecerahan (Algoritma III.1).
3. **Model:** tiga kondisi pada potongan yang sama.
4. **Evaluasi:** label manual, akurasi per kelompok, kesenjangan, SK bootstrap blok, dan McNemar (Algoritma III.3).

### Data
- **Sumber:** rekaman video acara masyarakat di Papua (`pesta_babi.mp4`, 25 fps, sekitar 96 menit).
- **Pengambilan frame:** jalan mode debug, 100 frame sampel. Fps pengambilan sampel tidak tercatat. Bila 2 fps, seluruh potongan berasal dari sekitar **48 detik awal** rekaman. Ini keterbatasan.
- **Potongan:** 227 potongan dari 55 frame.
- **Label putaran 1** (satu anotator, yaitu penulis): Netral 80, Senang 34, Sedih 12, Terkejut 8, Takut 7, Jijik 2, Marah 1, Ambigu 83.
- **Penyaringan:** 227, lalu 144 tanpa Ambigu, lalu 141 tanpa kelas jarang (Marah 1, Jijik 2), lalu **135** (enam gagal deteksi ulang ArcFace).
- **5 kelas evaluasi:** Takut, Senang, Netral, Sedih, Terkejut.

### Kelompok kecerahan (Algoritma III.1)
- **Skor:** s = 0,2·mean(L) + 0,3·median(L) + 0,5·mean(L wilayah tengah), dengan wilayah tengah berupa persegi bersisi 0,4·min(tinggi, lebar). Skor dihitung dari **seluruh potongan, termasuk latar dan rambut**.
- **Nama di naskah:** Gelap (s < 100), Gelap-Sedang (100 ≤ s < 150), Gelap-Terang (150 sampai < 190), Terang (≥ 190).
- **Distribusi 227 potongan:** 159 Gelap, 65 Gelap-Sedang, 3 Gelap-Terang, 0 Terang.
- **Pada 135 potongan:** **89 Gelap, 46 Gelap-Sedang.**
- **Nama di slide terakhir:** Kecerahan Rendah (= Gelap), Kecerahan Sedang (= Gelap-Sedang), Kecerahan Tinggi (= Gelap-Terang). Alasannya ada di bagian 9.

### Tiga kondisi model
1. **HSEmotion** (`enet_b0_8_best_vgaf`, ONNX, 8 kelas, softmax lalu argmax). Dipakai apa adanya. Contempt tidak pernah diprediksi. Prediksi di luar 5 kelas (misalnya Marah) dihitung salah.
2. **CLAHE adaptif lalu HSEmotion (RQ2):**
   - CLAHE hanya pada kanal L, ubin 8×8.
   - Batas klip c = 3,5 − 2,0·(s − 60)/160, dibatasi pada [1,5; 3,5].
   - Perbedaannya dengan Melanin-aware asli: clip kontinu (bukan per kategori), ubin 8×8 (bukan 16×16), dan tanpa langkah lain.
3. **ArcFace + Regresi Logistik (RQ3, Algoritma III.2):**
   - Deteksi dan penyelarasan ulang, embedding `w600k_r50` 512 dimensi, ArcFace dibekukan.
   - LR multinomial, L2, lbfgs, bobot kelas seimbang, 1.000 iterasi. Kelas dengan kurang dari 5 sampel dikeluarkan.
   - Blok waktu = indeks frame dibagi 3.
   - Validasi silang 5 lipatan `StratifiedGroupKFold` per blok, seed 42. Hasilnya prediksi *out-of-fold*.
   - **Tidak setara dengan HSEmotion:** LR dilatih pada sampel ini dan hanya bisa memilih 5 kelas.

### Metrik dan statistik (Algoritma III.3)
- **Kesenjangan:** G = Acc(Gelap) − Acc(Gelap-Sedang). Juga dihitung akurasi kelompok terburuk, macro-F1, dan recall per kelas di dalam kelompok.
- **SK 95%:** bootstrap blok, 16 blok waktu diambil ulang 2.000 kali (seed 42), persentil 2,5 dan 97,5. Perbandingan berpasangan dihitung pada pengambilan ulang yang sama.
- **Uji:** McNemar eksak untuk dua kondisi pada potongan yang sama, dan uji eksak Fisher untuk asosiasi kelompok dengan benar atau salah.
- **Aturan baca:**
  - SK tidak memuat nol: **terukur**
  - memuat nol pada salah satu dari dua pengelompokan: **indikatif**
  - memuat nol: **tidak dapat disimpulkan**
- **Dua pengelompokan:** pengelompokan penuh (135) dan pengelompokan tervalidasi (78 potongan, cocok 78/78).

---

## 5. Hasil (Protokol A, 135 potongan)
| | HSEmotion | CLAHE + HSEmotion | ArcFace + LR |
|---|---|---|---|
| Akurasi keseluruhan | 0,363 (macro-F1 0,249) | 0,326 | 0,407 (macro-F1 0,272) |
| Akurasi Gelap (n = 89) | 0,483 | 0,438 | 0,449 |
| Akurasi Gelap-Sedang (n = 46) | 0,130 | 0,109 | 0,326 |
| Kesenjangan G | **0,353 (SK 0,182 sampai 0,540)** | 0,330 | **0,123 (SK −0,038 sampai 0,282)** |

- **RQ1, terukur.** Kesenjangan 0,353. Kontributor terbesarnya adalah **Netral dibaca Marah**: 12 dari 21 potongan Netral Gelap-Sedang, dibanding 6 dari 55 potongan Netral Gelap. Laju prediksi Marah 47,8% di Gelap-Sedang dan 16,9% di Gelap. Akurasi kelompok terburuk 0,130.
- **RQ2, tidak dapat disimpulkan.** CLAHE mengubah 32 dari 135 prediksi, tetapi perubahan kesenjangan hanya −0,023 (SK −0,136 sampai 0,073). Netral dibaca Marah tidak berubah. Pada pengenalan identitas Melanin-aware membantu, tetapi pada ekspresi varian ini tidak.
- **RQ3, indikatif.**
  - Selisih kesenjangan HSEmotion − ArcFace = 0,229 (SK 0,054 sampai 0,442) pada pengelompokan penuh, tetapi memuat nol pada pengelompokan tervalidasi.
  - McNemar keseluruhan p = 0,461. Per kelompok: Gelap p = 0,728, Gelap-Sedang p = 0,022.
  - Akurasi keseluruhan kedua model tidak berbeda signifikan.

### Uji ketahanan
- **Di frame yang sama** (78 potongan dari 20 frame): kesenjangan HSEmotion 0,467 (SK 0,304 sampai 0,667), CLAHE perubahan 0,000, ArcFace 0,209 (perubahan −0,258, SK memuat nol).
- **Tanpa satu blok waktu** (16 kali): rentang kesenjangan HSEmotion 0,308 sampai 0,402, CLAHE 0,294 sampai 0,357, ArcFace 0,079 sampai 0,168.
- **Pelabelan ulang putaran 2 (EXP-012, Protokol B):**
  - 148 dari 227 potongan diberi label Ambigu (ekspresi tidak dapat dinilai)
  - akurasi HSEmotion yang sama 0,279 terhadap label lama dan 0,162 terhadap label baru (68 potongan)
  - kecocokan label lama dan baru 58,8%
  - Kesimpulannya, kualitas label membatasi kesimpulan.

### Analisis tambahan 1 Desember 2026: dua anotator independen dan Monk
Rencana analisis dikunci sebelum label ada (`docs/sensitivity_annotators_135/`).
- **Dua anotator independen** (A1 dan A2, dibutakan dari label dan prediksi) melabel ulang 135 potongan yang sama:
  - **Kappa** A1 dengan putaran 1 = 0,41, A2 dengan putaran 1 = 0,42, A1 dengan A2 = 0,58
  - **Kesenjangan HSEmotion bertahan di semua versi label:**
    - A1: 0,260 (0,115 sampai 0,423)
    - A2: 0,353 (0,192 sampai 0,522)
    - A1 dan A2 sepakat (82 potongan): 0,446 (0,246 sampai 0,643)
    - ketiganya sepakat (60 potongan): 0,542 (0,334 sampai 0,749)
- **Penilaian warna kulit Monk** (1 terang, 10 gelap):
  - ICC(2,1) = 0,86 dan ICC(2,2) = 0,93
  - korelasi dengan skor piksel −0,56
  - **rata-rata Monk kelompok piksel hampir sama: Gelap 7,75, Gelap-Sedang 7,23**
  - **Kelompok Monk berukuran sama (46 paling terang dan 89 lainnya):** akurasi kelompok lebih terang 0,478 dan lebih gelap 0,303, sehingga **arah kesenjangan terbalik**, −0,175 (SK −0,315 sampai −0,002)
  - **Eksploratif:** kulit lebih gelap menurut manusia **dan** gambar lebih terang menurut piksel sama-sama berkaitan dengan akurasi lebih rendah
- **Tafsir:** kesenjangan RQ1 adalah kesenjangan **antar-kelompok kecerahan gambar**, belum terbukti sebagai kesenjangan warna kulit. Ini belum dimasukkan ke naskah dan perlu didiskusikan dengan pembimbing.

---

## 6. Benang merah dan kebaruan
- **Benang merah:** RQ1 mengukur dan menemukan kesenjangan yang terukur. RQ2 (perbaikan gambar) tidak mengubahnya. RQ3 (ganti model) tampak menjanjikan, tetapi belum terbukti. **Data paling sesuai dengan dugaan bahwa kesenjangan lebih terkait dengan cara model membaca ekspresi daripada kontras gambar. Dugaan ini belum diuji langsung.**
- **Kebaruan yang aman diklaim:**
  1. Perbaikan kontras Melanin-aware yang membantu pengenalan identitas **tidak mengurangi kesenjangan pengenalan ekspresi**.
  2. Pengukuran kesenjangan FER pertama pada rekaman nyata masyarakat Papua tanpa label demografis (sejauh penelusuran pustaka).
  3. Pola kesalahan spesifik: Netral dibaca Marah.
  4. Prosedur evaluasi untuk data kecil dari video: bootstrap blok, pemeriksaan di dalam frame, dan sensitivitas label.
  5. Proksi kecerahan piksel tidak cukup mewakili warna kulit.
- **Jangan diklaim:** model baru, bias teratasi, generalisasi ke masyarakat Papua, hubungan sebab-akibat, atau perbandingan gelap lawan terang.

## 7. Keterbatasan
- proksi kecerahan bercampur cahaya, dan hanya dua kelompok gelap
- sampel kecil (46 Gelap-Sedang)
- label utama dari satu anotator (diuji ulang oleh dua anotator, kappa sedang)
- tanpa identitas orang, sehingga orang yang sama bisa muncul di data latih dan uji
- satu rekaman dan kemungkinan kurang dari satu menit
- RQ2 dan RQ3 retrospektif
- SK dari hanya 16 blok, jadi bersifat perkiraan
- skor yang sama membentuk kelompok dan mengatur CLAHE
- hanya satu varian Melanin-aware yang diuji
- dataset tidak boleh dipublikasikan

---

## 8. Naskah tesis
| Versi | Lokasi | Catatan |
|---|---|---|
| **v1** | `docs/thesis-latex/` | Kelas `report` dan `itb-thesis.sty` (natbib). PDF: `23524301_Marde Fasma_FER_clean.pdf` (88 halaman) dan versi tinjauan (89 halaman) |
| **v2 (templat baru)** | `docs/thesis-latex-v2/` | Templat ITB dari `github.com/dartikaanie/Thesis_sord` (preamble saja, isi tesis orang itu tidak disalin). XeLaTeX dan biber, biblatex-chicago. PDF: `Tesis.pdf` (94 halaman). Kompilasi: `xelatex Tesis && biber Tesis && xelatex Tesis && xelatex Tesis` |

- **Struktur:** Bab I Pendahuluan, II Tinjauan Pustaka, III Metodologi Penelitian (termasuk subbab Arsitektur dan Algoritma dengan Algoritma III.1 sampai III.3), IV Hasil dan Pembahasan, V Kesimpulan, lalu Lampiran A sampai E (implementasi dan reproduksi, tabel tambahan, gambar tambahan, protokol anotasi, kamus data).
- **Atribusi:** Melanin-aware diatribusikan eksplisit di Bab I, II, III, IV, dan V.
- **Lembar pengesahan:** scan bertanda tangan masih memakai nama prodi lama (Magister Smart System), jadi naskah memakai halaman pengesahan **tanpa tanda tangan** sampai ditandatangani ulang.
- **Turnitin:** indeks kemiripan 1% (naskah 26 November 2026, 18.758 kata).
- **Paket lama belum disinkronkan dengan subbab arsitektur:** `docs/delivery_pak_fadhil_2026-11-26/`, `docs/deliverables/`, dan `docs/handoff_for_pak_fadhil/`.

## 9. Slide seminar
- **Versi terakhir:** `docs/presentation/sidang-tesis/Seminar_Tesis_FER_Marde_Fasma_Aza_2026-12-01_v19.pptx` (49 slide, 26 utama). Dibuat dengan python-pptx dari `build_deck_seminar_v19.py`.
- **Isi v19:**
  - logo segel ITB biru (slide 1 putih)
  - transisi Fade
  - QR ke demo di slide penutup
  - slide "Kerangka analisis" lima lapis
  - kesimpulan berbentuk benang merah
  - lampiran: benang merah, arsitektur, arsitektur berdampingan dengan Purba, algoritma, penjelasan sederhana untuk awam, progres, riwayat eksperimen, grafik naskah, bukti, demo, Appearance Simulation, dan dua anotator dengan Monk
- **Istilah kelompok di slide:** Kecerahan Rendah, Sedang, dan Tinggi. Padanannya dengan naskah disebut di slide 5.
- **Slide 12 dan lampiran demo memuat frame dengan wajah yang bisa dikenali.** Hanya untuk forum seminar, jangan disebarkan.
- **Umpan balik seminar:** dosen menyebut PPT ini **sebagai yang terburuk**. Kemungkinan penyebabnya: terlalu banyak slide dan teks untuk 20 menit, terlalu banyak kalimat kehati-hatian di slide, desain monoton, dan banyak perubahan menit akhir. **Untuk sidang, rekomendasinya 12 sampai 15 slide, satu pesan per slide, visual lebih banyak, dan kehati-hatian dipindah ke catatan pembicara.** Detail kritik dosen belum diketahui.
- **Persiapan tanya jawab:** `REVIEW_SLIDE_v14_2026-12-01.md`, dalam bahasa sederhana. Nomor slidenya bergeser satu mulai slide 16 di v19.

## 10. Demo dan simulasi
- **Aplikasi:** Expression Monitor (`tools/expression_monitor/`), server Python dan halaman web.
  - Masukan: **kamera atau berkas video**.
  - Deteksi InsightFace, tiga konfigurasi berdampingan (HSEmotion asli, HSEmotion dengan CLAHE adaptif, ArcFace + LR). ArcFace dengan CLAHE dimatikan karena tidak pernah dievaluasi.
  - Pelacakan wajah, grafik keyakinan per model, ringkasan ekspresi, dan **68 titik landmark** (InsightFace `landmark_3d_68`, hanya untuk tampilan) dengan tombol *Show landmarks*.
  - Checkpoint ArcFace + LR demo dilatih pada 135 potongan putaran 1.
- **Deployment:** VPS, container `fer-demo:3`, Caddy dengan HTTPS di `https://fer.103-150-191-108.sslip.io/`.
  - Biasanya terlindung login.
  - Dibuka publik hanya 1 Desember 2026 dan **terkunci otomatis 23.59 WIB** lewat timer `fer-relock-20261201`.
  - Sesi per tab browser, maksimal 12, dibersihkan setelah 5 menit menganggur. Gambar tidak disimpan.
  - Cadangan dan rollback tercatat di `docs/deployment/FER_DEMO_DEPLOYMENT_REPORT.md`.
- **Demo lokal:** klik dua kali `docs/presentation/sidang-tesis/Demo_FER_Lokal.command`. Server berjalan di `http://localhost:8770`.
- **Face Embedding (paper 4, KYC demo):** layanan terpisah di server, **sengaja tidak dibuka publik** karena menyimpan profil wajah.
- **Appearance Simulation** (`dashboard/appearance_simulation.js`):
  - Menggeser warna kulit secara sintetis hanya di area wajah (dari 68 landmark), dengan mode campuran *color* dan slider intensitas, lalu diteruskan ke tiga konfigurasi.
  - **Bukan simulator etnis Papua, tidak ada angka yang dikumpulkan, dan tidak membuktikan bias atau fairness.** Ini hanya alat eksplorasi.

---

## 11. Penelitian lanjutan (paper Q1), sedang dijeda
- **Arah:** fairness ditambah **pengembangan metode**. Disetujui Pak Fadhil, yang bersedia menjadi co-author.
- **Rancangan:** `docs/q1_paper/RANCANGAN_PENELITIAN_Q1_DRAFT_2026-11-30.md`
  - **Opsi A (dipilih):** klasifier fairness-aware di atas embedding ArcFace beku.
  - **Opsi B:** praproses adaptif sebagai ablasi.
  - **Venue:** Engineering Applications of AI (utama), IEEE Access (cadangan). Kuartil perlu dicek di SJR.
- **Data ekspansi** (`data/expansion_3groups_2026-11-26/`, dibatasi dan tidak dipublikasikan):
  - pesta_babi dan Kuali dipindai seluruhnya pada 0,5 fps
  - 2.410 kandidat, dikurangi 90 duplikat dan tumpang tindih (sudah direviu manual), menjadi **2.320**
  - Kecerahan Rendah 1.769, Sedang 494, Tinggi 57
  - kelompok ≥ 190 hanya 2 potongan, sehingga dikeluarkan
  - video ketiga Bakar Batu suku Dani (izin perlu dipastikan) hanya menambah 4 potongan Kecerahan Tinggi
- **QC:** ambang skor deteksi 0,60 dianalisis tetapi **tidak diterapkan**.
- **Monk:** menjadi variabel kulit utama. Validasi 60 wajah dengan 3 penilai menghasilkan ICC 0,93. Ukuran kulit pipi dan dahi dari piksel **tidak lebih baik** daripada skor lama.
- **Anotasi:**
  - protokol draft-v3 (label set B: 7 ekspresi + Ambigu, flag teknis terpisah, Monk)
  - pilot 50 sudah dilabel
  - paket 3 anotator dengan skema tumpang-tindih 25% sudah siap di `data/expansion_annotation_2026-11-30/kirim_A1..A3`
  - **pelabelan utama dijeda** atas permintaan penulis
- **Kelas evaluasi:** subset kelas dan aturan jumlah minimum **belum diputuskan**.

## 12. Pekerjaan yang masih terbuka
1. Tanda tangan ulang lembar pengesahan dengan nama prodi baru.
2. Konfirmasi terjemahan judul bahasa Inggris.
3. Diskusi dengan pembimbing tentang tafsir RQ1 (kecerahan gambar, bukan warna kulit) dan penyeragaman istilah di naskah.
4. Detail metode yang belum tercatat: fps pengambilan sampel, dan apakah prediksi ditampilkan ke anotator pada putaran 1.
5. Opsional: anotator ketiga untuk memperkuat temuan Monk, serta sensitivitas RQ2 dengan CLAHE standar (clip 2,0) dan Melanin-aware asli kalau nilai clip dari Purba tersedia.
6. Menyusun ulang slide untuk sidang dengan prinsip sederhana (bagian 9).
7. Menyinkronkan paket lama dengan naskah terbaru.

## 13. Peta berkas penting
| Isi | Lokasi |
|---|---|
| Naskah v1 / v2 | `docs/thesis-latex/`, `docs/thesis-latex-v2/` |
| Hasil RQ | `reports/fairness_135/`, `reports/clahe_fairness_135/`, `reports/arcface_evaluation/`, `reports/sensitivity_135/` |
| Pelabelan ulang | `experiments/EXP-012-relabel/` |
| Dua anotator dan Monk | `docs/sensitivity_annotators_135/` |
| Slide dan tanya jawab | `docs/presentation/sidang-tesis/` |
| Berkas cetak seminar | `docs/print_seminar_2026-11-26/` |
| Demo | `tools/expression_monitor/`, `docs/deployment/` |
| Ekspansi dan rancangan Q1 | `docs/dataset_expansion/`, `docs/q1_paper/` |
