import React from 'react'
import ReactDOM from 'react-dom/client'
// Fonts are bundled locally so the app never contacts a font CDN.
import '@fontsource-variable/public-sans'
import '@fontsource-variable/source-serif-4'
import '@fontsource-variable/geist'
import App from './App'
import './styles.css'
import './glass.css'
import './sleek.css'

ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>)
