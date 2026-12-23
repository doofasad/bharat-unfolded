import './style.css';

export const metadata = {
  title: 'Bharat Unfolded · Studio Operations',
  robots: { index: false, follow: false },
  description: 'Autonomous Shorts production, quality pipeline, and publishing command center for Bharat Unfolded.',
};

const applyTheme = `try{var t=localStorage.getItem('bharat-theme');if(t!=='light')document.documentElement.setAttribute('data-theme','dark')}catch{document.documentElement.setAttribute('data-theme','dark')}`;

export default function Layout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <script dangerouslySetInnerHTML={{ __html: applyTheme }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
