# Günlük pano

Şifreli kişisel pano. Veri yalnız şifreli olarak (`veri.enc.json`, AES-256-GCM, PBKDF2-SHA256 ile türetilen anahtar) yayınlanır; sayfa açılınca şifre sorar.

- `uret/` — veriyi üreten ve şifreleyen betikler, sayfa şablonu
- `.github/workflows/yayinla.yml` — yarım saatte bir veriyi okur, değiştiyse `gh-pages` dalına yayınlar

Gerekli gizli ayarlar (Settings › Secrets and variables › Actions): `PANO_SIFRE`, `TJK_OKUMA_ANAHTARI`.
