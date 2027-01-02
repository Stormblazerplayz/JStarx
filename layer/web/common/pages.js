/* The pages of Settings: used by Settings itself, and by search (type "wifi" anywhere on the desk).
   id, name, line icon, what it is about, more words that search looks at, and the names of its settings (only those that every
   JStarx has; what just some computers have is in the words). tests/test_settings_search.py keeps this and settings.js together. */
(function () {
  'use strict';
  const S = window.StarX;
  S.pages = [
    { id: 'wifi', name: 'Wi-Fi', icon: 'wifi', about: 'Networks and passwords', words: 'internet network wireless lan cable ethernet connect address signal router networks around you' },
    { id: 'desk', name: 'Desk', icon: 'ruler', about: 'Mat, paper, marker and text size', words: 'look wallpaper background picture theme dark light night colour color appearance font letters animation',
      sets: ['Mat', 'Things on the mat', 'Paper', 'Marker', 'Text size', 'Movement', 'Bounce'] },
    { id: 'rail', name: 'Rail and island', icon: 'pegs', about: 'The tools on the left, the tape at the top', words: 'dock taskbar launcher icons pin clock notifications do not disturb every tool and the trays',
      sets: ['Size of the tools', 'Swing on their hooks', 'Hide the rail', 'Tools on the rail', 'Show the seconds', 'Show AI jobs', 'Show messages', 'Quiet', 'Tools in one row', 'Look at the board', 'Put the trays back'] },
    { id: 'screen', name: 'Screen', icon: 'display', about: 'Size, TV and when it turns off', words: 'display monitor resolution hdmi sleep saver scale size of everything the desk rests after boot screen when the jetson starts nobody is there on a tv over wifi cast miracast chromecast choose find by itself to use first picture pictures now',
      sets: ['The screen turns off after'] },
    { id: 'sound', name: 'Sound', icon: 'volume', about: 'How loud it is', words: 'speaker audio music loud quiet headphones volume mute' },
    { id: 'power', name: 'Speed and heat', icon: 'bolt', about: 'Power mode, fan and AI day and night', words: 'cpu cores slow temperature hot cool battery always on 24/7 fan',
      sets: ['Low power', 'Power saver', 'Balanced', 'Fast', 'Full power', 'AI day and night'] },
    { id: 'memory', name: 'Memory', icon: 'memory', about: 'What is using it', words: 'ram swap slow keep half of it free',
      sets: ['Make room now', 'Where it is', 'What uses the most'] },
    { id: 'storage', name: 'Storage', icon: 'disk', about: 'Free space on the card', words: 'disk sd card full delete files',
      sets: ['Clean up', 'Your biggest folders'] },
    { id: 'spark', name: 'Spark', icon: 'sparkle', about: 'The model and how it talks', words: 'ai assistant chat tokenizer the model download it use a file thinking quicker answers fast cores for spark how much it remembers memory start spark again stop personality how spark talks' },
    { id: 'updates', name: 'Updates', icon: 'download', about: 'Get the newest JStarx', words: 'version upgrade github new notes jstarx and its system under it undo go back one version get updates from branch before',
      sets: ['Update by itself'] },
    { id: 'repair', name: 'Repair', icon: 'shield', about: 'Check JStarx and fix it', words: 'fix broken problem help health deep check start over settings reset jstarx factory what jstarx does by itself watchdog',
      sets: ['Quick check'] },
    { id: 'you', name: 'You', icon: 'user', about: 'Name, password and clock', words: 'user account login log in getting in start without a password autologin clock time zone hour city country ssh hostname privacy where you are',
      sets: ['Your name', 'Name of this computer', 'Password', 'Log in from another computer', '24 hours'] },
    { id: 'about', name: 'About', icon: 'info', about: 'This Jetson and JStarx', words: 'kernel info model processor linux nixos board version licence license',
      sets: ['This computer', 'What runs on it'] },
  ];
  /** What fits in Settings, the best first: [{ page, set, s }]. set: the one setting that was meant, or '' for the page. */
  S.findPages = function (typed) {
    return S.pages.map(page => {
      const sets = page.sets || [], s = S.fits(typed, page.name, `${page.about} ${page.words}`);
      const one = sets.map(set => ({ set, s: S.fits(typed, set) })).sort((a, b) => a.s - b.s)[0];
      if (one && one.s < s) return { page, set: one.set, s: one.s };
      return { page, set: '', s: s < 9 ? s : S.fits(typed, page.name, [page.about, page.words].concat(sets).join(' ')) };  // "swing tools"
    }).filter(x => x.s < 9).sort((a, b) => a.s - b.s);
  };
})();
