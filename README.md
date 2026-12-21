# epc-demo
ETC Demo Application

# EPC data tool demo: Grade 3 reading

A static prototype: plain HTML, JavaScript (d3), and the data in `data.js`.
No server-side code, no build step, no outside requests. Showcases possible examples of public metrics integrated across a web interface. 

## Files
- `index.html` — the page
- `data.js` — the prepared data, embedded so the page works anywhere
- `d3.v7.min.js` — charting library (bundled, no CDN)
- `package.json` — only for hosts that need a start command


## Deploy 
1. Upload Folder

## Updating the data
Re-run `filter_mca.py` on the MDE files, then `build.py` to regenerate the CSVs,
then regenerate `data.js` from them.

## Sharing
`?district=Northfield&group=English%20learners` opens the page on that view.

Data: Minnesota Department of Education, MDE Data Center public assessment files from https://education.mn.gov/MDE/Data.
