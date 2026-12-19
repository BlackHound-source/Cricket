/// <reference types="vite/client" />
import kabaddi from '../../../photos/Gemini_Generated_Image_0f055a6e404e1a8e.png';
import rugby from '../../../photos/Gemini_Generated_Image_68980bbe49042806 copy 2.png';
import basketball from '../../../photos/Gemini_Generated_Image_68980bbe49042806 copy.png';
import volleyball from '../../../photos/Gemini_Generated_Image_68980bbe49042806-2.png';
import hockey from '../../../photos/Gemini_Generated_Image_68980bbe49042806-3.png';
import football from '../../../photos/Gemini_Generated_Image_68980bbe49042806.png';
import cricket from '../../../photos/Gemini_Generated_Image_7e00453d2d72781f.png';

export const sports = [
  { name: 'Football', image: football, question: 'Which midfield pairing can win the ball and start a counterattack?' },
  { name: 'Basketball', image: basketball, question: 'Which five players balance perimeter shooting with protection at the rim?' },
  { name: 'Rugby', image: rugby, question: 'When should a team kick for territory and when should it keep possession?' },
  { name: 'Volleyball', image: volleyball, question: 'Which rotation gives the setter the most attacking options?' },
  { name: 'Kabaddi', image: kabaddi, question: 'Which raiders can win points while keeping enough defenders on the mat?' },
  { name: 'Hockey', image: hockey, question: 'How can a team press high without leaving the centre exposed?' },
  { name: 'Cricket', image: cricket, question: 'How much batting depth can a side add while covering the death overs?' },
];

export const ASSETS = {
  logo: '/assets/media_1797660555789_ced82a7a.jpg',
};

export const CHAPTERS = [
  { id: 'hero', number: '01', label: 'THE GAME. DECODED.' },
  { id: 'algorithm', number: '02', label: 'CRICKET RECORDS' },
  { id: 'arena', number: '03', label: 'FRANCHISE SQUADS' },
  { id: 'engine', number: '04', label: 'MATCH SIMULATION' },
  { id: 'terminal', number: '05', label: 'ANALYTICS TERMINAL' },
  { id: 'twin', number: '06', label: 'PLAYER SEARCH' },
  { id: 'motion', number: '07', label: 'CRICKET TOOLS' },
  { id: 'global', number: '08', label: 'COMPETITION COVERAGE' },
  { id: 'finale', number: '09', label: 'MATCH PREPARATION' },
];
