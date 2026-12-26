import { Work_Sans, DM_Mono } from 'next/font/google';
import './gojinko.css';

const workSans = Work_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--font-work-sans',
  display: 'swap',
});

const dmMono = DM_Mono({
  subsets: ['latin'],
  weight: ['400', '500'],
  variable: '--font-dm-mono',
  display: 'swap',
});

export const metadata = {
  title: 'Bharat Unfolded · Studio Infrastructure',
  robots: { index: false, follow: false },
  description: 'Autonomous Shorts production, quality pipeline, and publishing console for Bharat Unfolded.',
};

const applyTheme = `try{if(localStorage.getItem('bharat-theme')==='dark')document.documentElement.setAttribute('data-theme','dark')}catch{}`;

export default function Layout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${workSans.variable} ${dmMono.variable}`}>
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <script dangerouslySetInnerHTML={{ __html: applyTheme }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
