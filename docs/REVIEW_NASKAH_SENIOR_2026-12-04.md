# Review naskah tesis (4 Desember 2026)

Naskah yang direview: `docs/thesis-latex-v2/Tesis.pdf` (126 halaman). Judulnya "Pengembangan Model Pengenalan Ekspresi Wajah Inklusif untuk Kelompok Kecerahan Kulit Gelap dalam Video Tak Terkendali".

Review ditulis dari tiga sudut pandang: peneliti senior, dosen pembimbing, dan profesor penguji. Setiap temuan diberi prioritas:
- **Kritis**: perlu dibereskan sebelum sidang.
- **Penting**: sangat disarankan dibereskan.
- **Minor**: perbaikan kecil.

Angka-angka baru di bawah dihitung dari `model_eval_iteration3/predictions.csv`.

---

## A. Peneliti senior (metodologi dan statistik)

### A1. Kritis: penurunan "salah dibaca Marah" sebagian besar karena model lebih jarang memprediksi Marah
Klaim utama RQ3 adalah bahwa model inklusif-ekspresi mengurangi wajah yang keliru dibaca Marah, dari 24,4% menjadi 13,0%. Namun kelas Marah secara keseluruhan memberi gambaran lain:

| Model | Prediksi Marah | Benar | Presisi | Recall | F1 Marah | Salah Marah |
|---|---:|---:|---:|---:|---:|---:|
| HSEmotion | 102 | 23 | 0,225 | 0,676 | 0,338 | 79/324 |
| Fitur HSEmotion + LR | 36 | 8 | 0,222 | 0,235 | 0,229 | 28/324 |
| Model inklusif-ekspresi | 50 | 8 | **0,160** | 0,235 | **0,190** | 42/324 |
| Model inklusif-ArcFace | 9 | 3 | 0,333 | 0,088 | 0,140 | 6/324 |

Artinya:
- Model inklusif-ekspresi memprediksi Marah 50 kali, separuh dari HSEmotion. Karena itu salah Marah ikut turun.
- Ketika model ini menebak Marah, tebakannya justru **kurang tepat** (presisi 0,160 berbanding 0,225), dan F1 Marah-nya lebih rendah.
- Penguji yang teliti akan bertanya apakah ini perbaikan, atau hanya pergeseran ambang keputusan akibat bobot kelas seimbang.

**Saran:**
- Laporkan presisi, recall, dan F1 Marah di Bab IV.
- Ubah klaimnya menjadi "mengurangi frekuensi tuduhan Marah yang keliru, dengan biaya pada recall dan presisi Marah".
- Lebih kuat lagi, bandingkan pada titik operasi yang sama. Contohnya, atur ambang HSEmotion sampai jumlah prediksi Marah-nya sama dengan 50, lalu lihat apakah salah Marah-nya masih lebih tinggi. Kalau model inklusif-ekspresi tetap lebih baik pada jumlah prediksi yang sama, klaimnya jauh lebih kuat.
- Langkah ini kecil dan memakai prediksi yang sudah tersimpan. Saya bisa mengerjakannya.

### A2. Kritis: di dalam model inklusif-ekspresi, CLAHE menambah salah Marah
Dibanding fitur ekspresi tanpa CLAHE, CLAHE memperkecil kesenjangan (+0,058) dan menaikkan akurasi Gelap (+0,038). Namun CLAHE juga **menaikkan salah Marah** dari 28 menjadi 42 dari 324 potongan, dan menurunkan presisi Marah dari 0,222 menjadi 0,160.

Bab V sekarang hanya melaporkan sisi positifnya. Pertukaran ini harus ditulis, karena penguji bisa menghitungnya sendiri dari tabel Bab IV, yang memuat 8,6% berbanding 13,0%.

### A3. Penting: desain iterasi 3 dipilih setelah melihat data yang sama
Keterbatasan ini sudah ditulis, dan itu baik. Untuk sidang, siapkan dua hal:
1. Jawaban mengapa fitur ekspresi adalah pilihan yang paling wajar sebelum melihat hasil, karena ArcFace dilatih untuk identitas, bukan ekspresi. Argumen ini sudah ada di "Akar Masalah Iterasi 2" dan sebaiknya dipertegas.
2. Rencana uji pada data baru. Pilihan termurah adalah sisa 312 potongan iterasi 2 yang tidak punya label mayoritas jelas, yang bisa dilabel ulang oleh anotator baru, atau rekaman ketiga.

### A4. Penting: ukuran utama RQ belum terjawab positif
RQ utama menanyakan apakah model inklusif "mengurangi kesenjangan kinerja antar-kelompok". Jawabannya: kesenjangan akurasi belum mengecil secara signifikan ($-$0,118, SK $-$0,295 sampai 0,074). Hasil yang signifikan ada pada laju salah Marah, padahal ukuran ini ditambahkan setelah hasil awal iterasi 2 dilihat.

Kedua hal ini sudah dilaporkan dengan jujur. Pastikan abstrak, Bab V, dan PPT **tidak** menempatkan salah Marah sebagai ukuran utama. Ukuran utama tetap kesenjangan akurasi.

### A5. Penting: perbandingan berganda dan daya uji
- Ada banyak perbandingan: empat model, tiga kelompok, beberapa ukuran, dan tiga iterasi, tanpa koreksi.
- Kelompok Gelap-Terang hanya berisi 24 potongan.

Saran: tambahkan satu kalimat di Bab IV yang menyebut perbandingan mana yang ditetapkan sebagai **utama** (HSEmotion dibanding model inklusif pada kesenjangan G), dan sebut bahwa sisanya eksploratif. Pertimbangkan juga satu analisis daya uji sederhana: berapa besar kesenjangan yang bisa dideteksi dengan n = 185 dan 149.

### A6. Penting: definisi kesenjangan hanya Gelap dibanding Gelap-Sedang
G mengabaikan Gelap-Terang, padahal itu kelompok yang paling terang. Penguji bisa bertanya mengapa G tidak didefinisikan sebagai kelompok terburuk dikurangi kelompok terbaik, atau dibuat untuk ketiga kelompok. Jawabannya karena ukuran sampel, dan alasan ini perlu ditulis eksplisit di Metrik Evaluasi.

### A7. Minor
- Kesepakatan ekspresi rendah (alpha 0,28). Tunjukkan apakah hasil utama bertahan bila hanya memakai potongan dengan kesepakatan tinggi, misalnya paling sedikit tiga anotator yang sama. Ini uji kepekaan yang murah.
- Validasi kelompok kecerahan dengan skala Monk dinilai dari gambar yang sama. Hal ini sudah ditulis, dan sebaiknya juga disebut di abstrak sebagai keterbatasan.

---

## B. Dosen pembimbing (struktur, konsistensi, dan penulisan)

### B1. Penting: rumusan masalah di Bab I masih memakai angka BGR lama
§1.2 menyebut akurasi awal HSEmotion 22,47%, 10,77%, dan 27,67% pada 227 potongan. Angka ini dihitung sebelum bug BGR ditemukan. Ada dua pilihan:
- beri catatan bahwa angka ini adalah observasi awal dengan masukan BGR (lihat §IV sensitivitas), atau
- ganti dengan angka RGB.

Saat ini pembaca bisa mengira angka tersebut adalah hasil yang sahih.

### B2. Penting: Bab II masih tipis
- Seluruh naskah hanya memakai 28 entri pustaka. Untuk tesis magister, angka ini rendah.
- Bab II belum merangkum **temuan SLR sendiri** (Aza dkk. 2026), padahal SLR itu adalah tahap awal DSRM.
- Saran: tambahkan satu sampai dua paragraf temuan SLR (kategori metode, praproses, dan strategi pelatihan, serta kesenjangan yang ditemukan), dan lima sampai sepuluh rujukan FER fairness atau FER in-the-wild yang relevan.
- Untuk ini perlu abstrak atau PDF paper SLR-nya.

### B3. Penting: konfirmasi yang masih terbuka
- Ada lima penanda `\needsconfirmation` yang belum ditutup: tiga di Bab I (rumusan artefak, arah model inklusif, dan RQ revisi) dan dua di Bab III.
- Judul baru juga belum dikonfirmasi pembimbing.
- Semua ini sebaiknya dikonfirmasi sebelum naskah dikirim ke penguji.

### B4. Minor
- Komentar kepala Bab I masih menulis "dua iterasi DSRM". Ini hanya komentar dan tidak tercetak, tetapi sebaiknya dirapikan.
- Istilah "Gelap-Terang" terdengar kontradiktif bagi pembaca baru. Pertimbangkan menambah satu kalimat penjelasan saat pertama kali muncul ("kelompok paling terang di antara wajah yang seluruhnya gelap"), atau ganti namanya menjadi "Sedang-Terang".
- Bab I §1.3 menyebut "Arah penelitian ini adalah keadilan FER" dua kali, di §1.1 dan §1.3.

---

## C. Profesor penguji (kebaruan, klaim, dan pertanyaan sidang)

### C1. Kebaruan metode tipis
Fitur model terlatih yang dibekukan lalu dipakai klasifier linear (*linear probe*) adalah teknik standar, dan CLAHE juga standar. Kebaruan tesis lebih kuat pada:
1. konteks data, yaitu video nyata masyarakat Papua yang belum pernah dievaluasi;
2. prosedur evaluasi keadilan tanpa label demografis;
3. temuan bahwa kesimpulan keadilan berbalik antar-iterasi.

Saran: di Bab I dan PPT, urutkan kebaruan dengan menaruh poin 1 dan 3 paling depan, dan sebut model inklusif-ekspresi sebagai artefak DSRM, bukan sebagai metode baru. Naskah sudah menulis "tidak mengusulkan arsitektur baru", dan itu benar.

### C2. Judul baru menjanjikan "model inklusif"
Judul baru menekankan pengembangan model. Penguji akan menguji apakah model ini benar-benar inklusif. Jawaban jujurnya:
- akurasi kelompok terburuk dan salah Marah membaik;
- kesenjangan akurasi belum mengecil secara signifikan;
- presisi Marah turun (lihat A1).

Siapkan definisi operasional "inklusif" dalam tesis ini, misalnya "dirancang untuk wajah berkulit gelap melalui praproses yang disesuaikan kecerahan", dan tulis definisi itu di Bab I.

### C3. Kemungkinan pertanyaan sidang
1. Mengapa kesenjangan dihitung dari kecerahan piksel, bukan label warna kulit? Bagaimana memisahkan pengaruh pencahayaan?
2. Penurunan salah Marah terjadi karena model lebih jarang menebak Marah. Apa buktinya bahwa ini perbaikan? (A1)
3. Desain iterasi 3 dipilih setelah melihat hasil pada data yang sama. Bukankah ini *overfitting* pada data uji? (A3)
4. Mengapa hanya satu konfigurasi CLAHE yang diuji, dan dari mana batas klip 1,5 sampai 3,5?
5. Anotator semuanya dari luar Papua. Apakah label "Marah" mereka bias budaya?
6. Mengapa tidak melakukan *fine-tuning* HSEmotion pada data Papua?
7. Bagaimana hasil ini menuju "model terpadu" untuk kulit gelap dan terang, padahal kulit terang tidak diuji?
8. Kesepakatan anotator hanya 0,28. Apakah label mayoritas cukup andal untuk mengukur kesenjangan sebesar 0,07?

### C4. Kekuatan yang perlu ditonjolkan
- Kejujuran pelaporan: semua model dan semua iterasi dilaporkan, termasuk hasil negatif dan bug BGR.
- Pemeriksaan kepekaan terhadap pilihan model garis dasar (FER+ dan dua rilis HSEmotion lain).
- Validasi silang yang memisahkan identitas, dan *bootstrap* atas jendela waktu.
- Alat anotasi daring dengan kontrol kualitas, dan demo yang terbukti identik dengan jalur evaluasi.

---

## Prioritas perbaikan yang disarankan

1. **A1 dan A2**: tambahkan presisi, recall, dan F1 Marah, serta perbandingan pada jumlah prediksi Marah yang sama, ke Bab IV. Sesuaikan klaim di Bab V, abstrak, dan Bab I. Pekerjaan kecil, data sudah ada.
2. **B1**: beri catatan BGR pada angka awal Bab I.
3. **A4, A5, A6**: tegaskan ukuran utama, perbandingan utama, dan alasan definisi G.
4. **B2**: lengkapi Bab II dengan temuan SLR dan rujukan tambahan (perlu abstrak atau PDF SLR).
5. **B3, C2**: konfirmasi ke pembimbing, termasuk judul dan definisi "inklusif".
6. **A3, A7**: siapkan rencana uji data baru dan uji kepekaan kesepakatan tinggi untuk sidang.

---

## Status perbaikan (4 Desember 2026, sore)

Analisis tambahan dijalankan dengan `docs/dataset_expansion/review_analyses_2026-12-04.py`, dan hasilnya ada di `model_eval_review/results.json`. Pengecekan: probabilitas HSEmotion yang dihitung ulang cocok dengan prediksi tersimpan pada 358 dari 358 potongan.

| Poin | Status |
|---|---|
| A1 | Selesai. Tabel iterasi 3 kini memuat jumlah prediksi, presisi, dan F1 Marah. Tabel baru membandingkan kedua model pada titik operasi yang sama. **Pada 50 prediksi Marah, HSEmotion dengan ambang yang disesuaikan lebih baik** (salah Marah 10,5% berbanding 13,0%, dan 16 berbanding 8 potongan Marah dikenali). Klaim di Bab I, IV, V, dan abstrak dikoreksi: model inklusif-ekspresi *setara* dengan HSEmotion, dan prediksi Marah yang berlebihan lebih banyak ditentukan oleh ambang keputusan. |
| A2 | Selesai. Pertukaran CLAHE (salah Marah naik dari 28 menjadi 42) ditulis di Bab IV dan V. |
| A3 | Rencana uji data baru ada di Bab V, Kerja Lanjutan, langkah pertama dan keempat. |
| A4, A5 | Selesai. Bab III menyebut perbandingan utama (HSEmotion dibanding model inklusif pada G), menyebut bahwa sisanya eksploratif, dan mencantumkan selisih terkecil yang dapat dideteksi (sekitar 0,15). |
| A6 | Selesai. Alasan G memakai Gelap dan Gelap-Sedang ditulis di Bab III. |
| A7 | Selesai. Pada 140 potongan berkesepakatan tinggi, kesimpulannya sama: akurasi setara, dan kesenjangan model inklusif-ekspresi tidak lebih kecil. |
| B1 | Selesai. Catatan BGR ditambahkan pada angka awal di Bab I. |
| B2 | Selesai. Temuan SLR dirangkum di Bab II (abstrak dari OpenAlex), ditambah 4 rujukan terverifikasi (Xu 2020, Cheong 2023, Dominguez-Catena 2024, Aff-Wild 2017). Total menjadi 33 entri pustaka. |
| B3 | **Belum.** Lima `\needsconfirmation` dan judul baru perlu dikonfirmasi pembimbing. |
| B4 | Selesai: komentar kepala, kalimat ganda, dan penjelasan Gelap-Terang. |
| C1 | Selesai. Urutan kebaruan menjadi data, bukti berbalik, lalu model sebagai artefak DSRM. Kebaruan pertama dikaitkan dengan kesenjangan SLR (populasi Asia Tenggara). |
| C2 | Selesai. Definisi operasional "inklusif" ditambahkan di Bab I. |

---

# Review putaran kedua (4 Desember 2026, malam)

Sejak putaran pertama, judul baru sudah diterapkan, keenam `\needsconfirmation` sudah ditutup (fps diverifikasi 2 frame per detik dari rekaman), dan klaim RQ3 sudah dikoreksi.

## Peneliti senior
- **R2-1, penting.** Bab V menjawab RQ1 sampai RQ3, tetapi belum ada satu kalimat jawaban untuk **RQ utama**. Jawabannya: model inklusif belum mengurangi kesenjangan secara signifikan, dan versi ekspresinya setara dengan HSEmotion.
- **R2-2, penting.** Temuan baru tentang ambang Marah dipilih pada data yang sama. Temuan ini bisa diperkuat tanpa data baru: pilih ambang di lipatan latih validasi silang, lalu terapkan ke lipatan uji. Kalau hasilnya bertahan, klaimnya jauh lebih kuat.
- **R2-3, minor.** Model inklusif-ekspresi hanya diuji dengan satu pengaturan regularisasi LR. Satu tabel kepekaan kecil (misalnya C = 0,1, 1, dan 10) akan menjawab pertanyaan "apakah hasilnya kebetulan pengaturan".

## Dosen pembimbing
- **R2-4, kritis (integritas).** Tabel Pernyataan Penggunaan AI menulis tingkat "Sedang" untuk penyusunan draf Bab I sampai V. Kenyataannya, AI menulis sebagian besar teks, abstrak, analisis, gambar, alat anotasi, dan demo. Tingkat dan cakupannya perlu disesuaikan agar jujur, misalnya penulisan teks "Tinggi", ditambah baris untuk pengembangan alat anotasi, demo, dan penelusuran serta verifikasi pustaka.
- **R2-5, penting.** Etika penelitian: cek apakah ITB mensyaratkan persetujuan etik untuk data wajah dan anotator manusia. Kalau ya, sebut nomornya di Bab III. Kalau tidak, sebut dasar izinnya (izin rekaman melalui pembimbing, persetujuan anotator, wajah disensor, dan dataset tidak dipublikasikan).
- **R2-6, minor.** Kata Pengantar belum berterima kasih kepada keenam anotator dan pihak pemberi izin rekaman.
- **R2-7, minor.** Enam peringatan *overfull* di halaman depan dan beberapa tabel (sampai 37 pt), perlu dirapikan sebelum cetak.

## Profesor penguji
- **R2-8, penting.** Pertanyaan sidang yang sekarang paling mungkin: "Kalau model inklusif-ekspresi hanya setara, apa yang dikembangkan oleh tesis berjudul pengembangan model?" Siapkan jawaban tiga lapis: (1) artefak DSRM yang diperbaiki lewat tiga iterasi dan memperbaiki kegagalan versi ArcFace, (2) temuan bahwa representasi identitas tidak cocok untuk ekspresi, (3) temuan ambang Marah yang langsung bisa diterapkan.
- **R2-9, minor.** Pertimbangkan satu kalimat di Bab V tentang mengapa *fine-tuning* tidak dilakukan (data berlabel hanya 358 potongan), karena ini pertanyaan sidang yang hampir pasti muncul.

## To-do list

| # | Tugas | Prioritas | Siapa |
|---|---|---|---|
| 1 | Perbarui tabel Pernyataan Penggunaan AI (R2-4) | Kritis | Kamu tentukan, aku tulis |
| 2 | Tambah jawaban RQ utama di Bab V (R2-1) | Penting | Aku |
| 3 | Validasi ambang Marah lewat validasi silang (R2-2) | Penting | Aku |
| 4 | Pernyataan etika atau izin di Bab III (R2-5) | Penting | Kamu cek ke prodi, aku tulis |
| 5 | Kalimat alasan tanpa *fine-tuning* di Bab V (R2-9) | Minor | Aku |
| 6 | Uji kepekaan regularisasi LR (R2-3) | Minor | Aku |
| 7 | Ucapan terima kasih anotator dan pemberi izin (R2-6) | Minor | Aku, perlu persetujuanmu |
| 8 | Rapikan enam *overfull* (R2-7) | Minor | Aku |
| 9 | Deploy ulang demo agar README terbaru ikut | Minor | Aku |
| 10 | PPT sidang dengan judul dan klaim terbaru | Penting | Aku |
| 11 | Konfirmasi judul, RQ, dan arah model ke pembimbing | Penting | Kamu |

---

# Review putaran ketiga (4 Desember 2026, larut malam)

Kondisi naskah saat review:
- Iterasi 3 sudah memakai kepala HSEmotion yang diadaptasi.
- Diagram arsitektur tiap iterasi sudah berupa alur yang menyorot tahap yang berubah.
- 31 kalimat kualitatif di bab hasil sudah diganti angka. Sisa 20 kalimat tanpa angka adalah kalimat pembingkaian atau alasan metodologis.
- Rujukan L2-SP (Li dkk. 2018) sudah ditambahkan untuk metode adaptasi kepala.

## Peneliti senior
- **R3-1, penting.** Pada 358 potongan yang sama, iterasi 3 sudah mencoba tiga varian: LR dari nol, kepala diadaptasi, dan Group DRO. Tulis bahwa p < 0,001 untuk varian akhir tetap signifikan setelah koreksi Holm atas tiga varian. Ini satu kalimat di Bab IV.
- **R3-2, penting.** Uji lintas rekaman pada *pesta babi* tipis (p = 0,050). Sudah dilaporkan apa adanya. Di sidang, sebut bahwa arahnya konsisten di kedua rekaman.
- **R3-3, minor.** Laporkan juga penurunan kesalahan relatif agar mudah dipahami. Kesalahan keseluruhan turun dari 56,1% menjadi 43,3%, atau berkurang 23% relatif.
- **R3-4, minor.** Recall Marah turun dari 23 menjadi 9 dari 34. Satu kalimat tentang konsekuensinya untuk penerapan (melewatkan kemarahan yang nyata) akan membuat pembahasan seimbang.

## Dosen pembimbing
- **R3-5, penting.** Lampiran belum memuat tabel lengkap semua varian iterasi 3 (LR dari nol, kepala diadaptasi dengan dan tanpa CLAHE, Group DRO). Tabel ini mendukung transparansi.
- **R3-6, penting.** Pernyataan etika atau izin belum ada di Bab III (lihat R2-5).
- **R3-7, minor.** Ucapan terima kasih untuk enam anotator dan pemberi izin rekaman di Kata Pengantar.
- **R3-8, minor.** Enam peringatan *overfull*.
- **R3-9, catatan integritas.** Tingkat di Pernyataan Penggunaan AI (opsi b) lebih rendah dari penggunaan sebenarnya pada kode, gambar, dan analisis. Keputusan ini sudah diambil penulis, dan dicatat di sini untuk diketahui.

## Profesor penguji
- **R3-10, penting.** Kebaruan metode: adaptasi kepala dengan regularisasi ke bobot awal adalah teknik transfer yang sudah dikenal (L2-SP). Kontribusinya ada pada penerapan dan pengujian terhadap kesenjangan antar-kelompok kulit gelap, bukan pada tekniknya. Bab I sudah menulis "tidak mengusulkan teknik baru", dan itu benar.
- **R3-11, penting.** Pertanyaan sidang yang paling mungkin:
  1. Apakah kenaikan karena menyesuaikan wajah Papua, atau menyesuaikan gaya enam anotator? Jawaban: uji lintas rekaman dan subset kesepakatan tinggi, tetapi pemisahan penuh butuh anotator baru.
  2. CLAHE tidak signifikan, mengapa tetap di model? Jawaban: konsisten dengan *Melanin-Aware*, arahnya positif (+0,036 akurasi, +0,043 Gelap), dan mengurangi salah Marah dari 36 menjadi 25.
  3. Mengapa kesenjangan tidak mengecil? Jawaban: semua kelompok naik, dan Group DRO juga tidak mengecilkannya, sehingga penyebabnya kemungkinan pada data atau kualitas citra.
- **R3-12, penting.** Demo di VPS masih memakai model lama. Kalau penguji mencoba demo, isinya tidak sesuai dengan naskah.

## To-do list

| # | Tugas | Prioritas | Siapa |
|---|---|---|---|
| 1 | Deploy demo model baru ke VPS (R3-12) | Penting | Aku, setelah kamu setuju |
| 2 | Kalimat koreksi Holm untuk tiga varian iterasi 3 (R3-1) | Penting | Aku |
| 3 | Tabel lengkap varian iterasi 3 di Lampiran (R3-5) | Penting | Aku |
| 4 | Pernyataan etika atau izin di Bab III (R3-6) | Penting | Kamu cek ke prodi, aku tulis |
| 5 | Siapkan jawaban tiga pertanyaan sidang (R3-11) | Penting | Kamu, aku bantu di PPT |
| 6 | Penurunan kesalahan relatif dan konsekuensi recall Marah (R3-3, R3-4) | Minor | Aku |
| 7 | Ucapan terima kasih di Kata Pengantar (R3-7) | Minor | Aku, perlu persetujuanmu |
| 8 | Rapikan enam *overfull* (R3-8) | Minor | Aku |
| 9 | PPT sidang | Penting | Aku |
| 10 | Konfirmasi judul, RQ, dan model akhir ke pembimbing | Penting | Kamu |
