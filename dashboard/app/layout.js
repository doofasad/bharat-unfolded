import './style.css';

export const metadata = {
  title: 'Bharat Unfolded · Studio Infrastructure',
  robots: { index: false, follow: false },
  description: 'Autonomous Shorts production, quality pipeline, and publishing console for Bharat Unfolded.',
};

const applyTheme = `try{if(localStorage.getItem('bharat-theme')==='dark')document.documentElement.setAttribute('data-theme','dark')}catch{}`;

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
