import { create } from 'zustand';

export const tools = {
  'Squad Lab': 'Choose a franchise and adjust the batting and bowling balance to build a playing XI.',
  'Tournament': 'Simulate the uploaded fixture list and compare top-four chances.',
  'Match Simulator': 'Compare two squads across repeated match scenarios.',
  'Player Intelligence': 'Look up season records and batter versus bowler matchups.',
  'Auction Room': 'Assess individual candidates or upload a shortlist for a franchise.',
  'Cap Projections': 'Compare run and wicket totals scaled to 14 matches.',
  'Data Centre': 'Upload match history, squads and fixtures.',
};
type Page = keyof typeof tools | 'Overview';
type Counts = { matches:number; delivery_rows:number };
interface Workspace {
  page: Page;
  setPage: (page:Page)=>void;
  status: (Counts & {
    seasons:string[]; competitions:string[]; competition_counts:Record<string,Counts>;
    squad_rows:number; fixtures_uploaded:boolean; first_date:string; last_date:string;
  }) | null;
  teams: {name:string;players:number}[];
  error:string;
}
export const useWorkspace = create<Workspace>(set => ({
  page:'Overview', setPage:page=>set({page}), status:null, teams:[], error:''
}));
export function openTool(page:Page) {
  useWorkspace.getState().setPage(page);
  document.getElementById('terminal')?.scrollIntoView({behavior:'smooth'});
  document.querySelector('.lab-body')?.scrollTo(0,0);
}
