// GitHub Pages, static export (owner, 26 Dec 2026: "Move it to github... dashboard on GitHub itself").
// Pages serves files and runs nothing, so there are no server routes here any more: the page reads the
// repo's own JSON from raw paths, Ask AI files an issue, and writes go through Telegram.
const basePath = process.env.PAGES_BASE_PATH || '';

export default {
  poweredByHeader: false,
  devIndicators: false,
  output: 'export',
  basePath,
  assetPrefix: basePath || undefined,
  images: { unoptimized: true },
  trailingSlash: true,
};
