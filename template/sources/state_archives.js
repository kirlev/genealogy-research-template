// Israel State Archives, run in the built-in browser's page. No sign-in needed.
//
// 1. SEARCH. Open https://www.archives.gov.il/חיפוש/חיפוש/?searchType=Archive&query=<words>
//    (add &currentPage=2 for more), then run this:
await new Promise(r => setTimeout(r, 5000));
const seen = new Map();
for (const a of document.querySelectorAll('main a[href*="/details/"]')) {
  const id = a.href.match(/details\/([^?]+)/)[1];
  if (seen.has(id)) continue;
  let p = a;
  for (let i = 0; i < 8 && p.parentElement && !/מזהה לציטוט/.test(p.innerText); i++) p = p.parentElement;
  seen.set(id, { id, title: a.innerText.trim(), about: p.innerText.replace(/\n+/g, ' | ').slice(0, 500) });
}
({ total: document.querySelector('main').innerText.match(/[\d-]+ מתוך [\d,]+/)?.[0], records: [...seen.values()] })

// 2. READ A REGISTER WITHOUT DOWNLOADING IT. Open https://www.archives.gov.il/details/<id>, wait for
//    the document to show, then run this with the names to look for. Page numbers are PDF pages.
//
// const names = ['אדלר', 'סטון'];
// const frame = [...document.querySelectorAll('iframe')].find(i => i.src.includes('viewer.html'));
// const pdf = frame.contentWindow.PDFViewerApplication.pdfDocument;
// const pages = [];
// for (let i = 1; i <= pdf.numPages; i++)
//   pages.push((await (await pdf.getPage(i)).getTextContent()).items.map(x => x.str).join(' '));
// Object.fromEntries(names.map(w => [w, pages.map((t, i) => t.includes(w) ? i + 1 : 0).filter(Boolean)]))

// 3. GET THE FILE LINK (lasts one hour) for `famsearch.py register-get`:
//
// new URL([...document.querySelectorAll('iframe')].find(i => i.src.includes('viewer.html')).src)
//   .searchParams.get('file').replace(/%25/g, '%')

// NAME SEARCH ACROSS ALL ARRIVAL REGISTERS (1919-1974), hosted by the Archives on Google Pinpoint:
//   https://journaliststudio.google.com/pinpoint/search?collection=585158a3cc8e02af&q=<name in Hebrew>
