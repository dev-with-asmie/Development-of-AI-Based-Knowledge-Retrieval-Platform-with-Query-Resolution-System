const esc = (v) => String(v ?? '').replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c])
// Uses the browser's "Save as PDF", which renders Indian scripts correctly
export function savePdf(title, blocks) {
  const w = window.open('', '_blank')
  if (!w) return window.alert('Allow pop-ups to save the PDF.')
  w.document.write(`<title>${esc(title)}</title><style>body{font-family:sans-serif;max-width:720px;margin:32px auto}p{white-space:pre-wrap}</style><h1>${esc(title)}</h1>${blocks.map(([h, b]) => `<h3>${esc(h)}</h3><p>${esc(b)}</p>`).join('')}`)
  w.document.close(); w.focus(); w.print()
}
