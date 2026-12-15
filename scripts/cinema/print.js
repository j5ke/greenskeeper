// Run with macOS sips -j. Black is the ink mask for the urethane shell.
const c=new Canvas(1200,1200).getContext('2d');
c.fillStyle='#ffffff';c.fillRect(0,0,1200,1200);
c.fillStyle='#000000';
// The renderer adds the app symbol above this wordmark from the original PNG.
c.font='128px TimesNewRomanPS-BoldItalicMT';c.fillText('Greenskeeper',600-c.measureText('Greenskeeper').width/2,656);
c.font='76px TimesNewRomanPS-BoldMT';c.fillText('1',580,766);
new Output(c,'ink','png').addToQueue();
