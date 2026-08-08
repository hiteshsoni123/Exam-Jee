import './globals.css';

export const metadata = {
  title: 'JEE AI Prep — Upload. Practice. Analyze.',
  description: 'AI-powered JEE preparation and mock exam platform',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
