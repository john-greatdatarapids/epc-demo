# epc-demo
ETC Demo Application

# EPC data tool demo: Grade 3 reading

A static prototype: plain HTML, JavaScript (d3), and the data in `data.js`.
No server-side code, no build step, no outside requests.

## Files
- `index.html` — the page
- `data.js` — the prepared data, embedded so the page works anywhere
- `data/*.csv` — the same data as downloadable CSVs
- `d3.v7.min.js` — charting library (bundled, no CDN)
- `package.json` — only for hosts that need a start command

## Run locally
Open `index.html` in a browser, or run `npx serve .`

## Deploy on Railway
1. Push this folder to a GitHub repo (or use `railway up` from this folder).
2. Create a Railway service from it. Railway runs `npm install` and `npm start`,
   which serves the folder on Railway's `$PORT`.
3. Under Settings > Networking, generate a domain.

Any static host works the same way (GitHub Pages, Netlify, Cloudflare Pages): upload the folder.

## Updating the data
Re-run `filter_mca.py` on the MDE files, then `build.py` to regenerate the CSVs,
then regenerate `data.js` from them.

## Sharing
`?district=Northfield&group=English%20learners` opens the page on that view.

Data: Minnesota Department of Education, MDE Data Center public assessment files.
