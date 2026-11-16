import React from 'react';
import {createRoot} from 'react-dom/client';
import App from './App';
import AccessGate from './components/AccessGate';
import './style.css';

createRoot(document.getElementById('root')).render(<AccessGate><App/></AccessGate>);
