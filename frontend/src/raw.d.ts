// A file read as text through Vite's `?raw` (the tests read the built modules this way).
declare module "*?raw" {
  const text: string;
  export default text;
}
