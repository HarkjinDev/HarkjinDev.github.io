// Run after topic splitting and mnemonic extraction so generated MathML never
// becomes searchable text or a second copy of a heading.
const fs = require('node:fs');
const path = require('node:path');
const katex = require('katex');

const root = path.resolve(process.argv[2] || 'subnote');
const index = JSON.parse(fs.readFileSync(path.join(root, 'topics.json'), 'utf8'));
const assets = path.join(root, 'katex');
const pkg = path.join(__dirname, 'node_modules/katex');
fs.mkdirSync(assets, {recursive: true});
for (const file of ['dist/fonts', 'dist/katex.min.css', 'LICENSE']) {
  fs.cpSync(path.join(pkg, file), path.join(assets, path.basename(file)), {recursive: true});
}

const cache = new Map();
let failures = 0;
function render(file) {
  const source = fs.readFileSync(file, 'utf8');
  if (!source.includes('data-tex=')) return 0;
  let count = 0;
  const html = source.replace(/<span data-tex="(inline|block)">([^<]*)<\/span>/g,
    (_, mode, escaped) => {
      count++;
      const tex = escaped.replaceAll('&lt;', '<').replaceAll('&gt;', '>').replaceAll('&amp;', '&');
      const key = mode + ':' + tex;
      if (!cache.has(key)) {
        let content;
        try {
          content = katex.renderToString(tex, {
            displayMode: mode === 'block', output: 'htmlAndMathml',
            throwOnError: true, trust: false, strict: 'ignore', maxSize: 50, maxExpand: 1000
          });
        } catch (error) {
          if (!(error instanceof katex.ParseError)) throw error;
          failures++;
          console.warn('::warning file=' + path.relative(process.cwd(), file) +
            '::KaTeX parse failure at offset ' + error.position + ', keeping source');
          content = '<code class="math-fallback">' + escaped + '</code>';
        }
        cache.set(key, '<span class="math-' + mode + '">' + content + '</span>');
      }
      return cache.get(key);
    });
  if (!count || html.includes('<span data-tex=') || !html.includes('</head>')) {
    throw new Error('Incomplete math conversion: ' + file);
  }
  const href = path.relative(path.dirname(file), path.join(assets, 'katex.min.css')).split(path.sep).join('/');
  fs.writeFileSync(file, html.replace('</head>', '<link rel="stylesheet" href="' + href + '">\n</head>'));
  return count;
}

let total = 0;
for (const [domain, info] of Object.entries(index)) {
  const full = render(path.join(root, domain + '.html'));
  let split = 0;
  for (const topic of info.topics) {
    split += render(path.join(root, 'topics', domain, topic.id + '.html'));
  }
  console.log(domain + ': ' + full + ' equations, ' + split + ' in topics');
  if (full && !split) throw new Error('No equations in split topics: ' + domain);
  total += full;
}
if (!total || failures === cache.size) throw new Error('No rendered equations');
console.log('KaTeX: ' + total + ' equations, ' + cache.size + ' unique, ' + failures + ' fallback');
