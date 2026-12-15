# Squares profile: setup (Marathi + English)

Ya zip madhe tumcha profile repo (`Gajanan-raje/Gajanan-raje`) sathi files ahet.

## Files
| File / folder | Kaam |
|---|---|
| `profile/config.json` | Tumchi sagli mahiti. Fakt hi file edit karaychi. |
| `profile/avatar.jpg` | Tumcha photo (plain background) |
| `profile/fetch.mjs` | GitHub cha real data ghete |
| `profile/render.mjs` | Cards ani README.md banavto |
| `profile/cards/` | Banlele cards (SVG) |
| `.github/workflows/profile-cards.yml` | Dar divashi automatic update |
| `package.json`, `.gitignore` | Node settings |

## Steps (GitHub website var)
1. Junya README chi copy save kara.
2. Repo madhe **Add file > Upload files**: `profile`, `package.json`, `.gitignore`, `README.md` upload kara. (`node_modules` upload karu naka.)
3. `.github/workflows/profile-cards.yml` navin file mhanun create kara (`Add file > Create new file`, nav type kara, paste kara).
4. **Settings > Actions > General > Workflow permissions > Read and write permissions > Save**.
5. **Actions** tab > **Profile cards** > **Run workflow**. Green tick yeparyant thamba.
6. Profile refresh kara. "Sample data" label geli pahije.
7. Junya workflows `streak.yml`, `profile-3d.yml`, tasech `profile/streak.svg` ani `profile-3d-contrib/` ata lagat nahit. Delete kela tari chalel.

## Mahiti badalaychi asel
Fakt `profile/config.json` edit kara ani commit kara. Cards swata redraw hotil.
Computer var kaam kartana adhi `git pull` kara, karan roj bot commit karto.

## Jar Action fail zali
- `npm install` error: computer var `npm install` chalva, mag `package-lock.json` upload kara.
- Push permission error: step 4 punha tapasa.
