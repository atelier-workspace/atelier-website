{
  // "Coming from…": what a visitor keeps, gains and misses today when moving from each app.
  // Facts come from each app's public pages as of December 2026; `column` is the app's column in the full table.
  const apps = [
    { name: 'Notion', column: 2,
      keep: ['Pages made of blocks, with the slash menu', 'Databases as a table, a board or a gallery', 'Properties, sorts and filters', 'Pages inside pages, and a Bin'],
      gain: ['Everything works offline, with no account', 'Opens in under half a second: no web page inside', 'Your notes encrypted on your computer, not readable on a server', 'Whiteboards, next to your pages', 'No limit and no paid plan: free and open source'],
      miss: ['Sync beyond your local network (version 1)', 'Calendar, timeline and chart views, and formulas', 'A phone app, and an iPad one before version 2', 'Writing together (not planned)', 'Publishing pages to the web', 'AI (version 2)'],
      move: 'Bring your workspace with you: Atelier imports a Notion export, pages and databases included.' },
    { name: 'Obsidian', column: 3,
      keep: ['Everything stays on your computer', 'No account needed', 'A canvas for cards (whiteboards with shapes, arrows and drawing)', 'Keyboard shortcuts, and search everywhere', 'Links between pages, and the list of what links back'],
      gain: ['Pages made of blocks you can drag around', 'Databases with their own pages, edited in place', 'Encryption on your disk, with no paid add-on', 'No web page inside: lighter and faster to open', 'Open source'],
      miss: ['Plain Markdown files: Atelier keeps its own encrypted format, with exports', 'Themes, and the graph view', 'Sync beyond your local network (version 1), and a phone app', 'Community plugins: board notes and tasks come in, the rest stays as text'],
      move: 'Bring your vault with you: Atelier imports it, notes, links, properties, attachments and canvases included.' },
    { name: 'AppFlowy', column: 4,
      keep: ['Open source, with a Rust core', 'Databases as a table, a board or a gallery', 'Works on your computer, without a server', 'Pages made of blocks, with the slash menu'],
      gain: ['Made for individuals, not for companies', 'Everything encrypted', 'Whiteboards, next to your pages', 'No storage limit and no paid plan'],
      miss: ['Calendar, timeline and chart views', 'Sync beyond your local network (version 1), and a phone app', 'A Windows version', 'Writing together (not planned)', 'AI (version 2)'],
      move: 'Bring your workspace with you: Atelier imports an AppFlowy backup, with its pages, databases and most views.' },
    { name: 'Anytype', column: 5,
      keep: ['Local-first, with no account to create', 'Everything encrypted', 'Databases to sort and filter your pages', 'Links between pages, and the list of what links back'],
      gain: ['Fully open source, not source-available', 'No web page inside: lighter and faster to open', 'Plain pages and tables: no object types to learn first', 'Whiteboards, next to your pages'],
      miss: ['Sync beyond your local network (version 1), and a phone app', 'List, calendar and graph views', 'A Windows version', 'Shared spaces with other people'],
      move: 'Bring your space with you: Atelier imports an Anytype export, with its pages, lists and files.' },
  ];
  const nameSlot = document.getElementById('from-name');
  const nameMeasure = document.getElementById('name-measure');
  const pick = document.getElementById('pick');
  const listOf = (items) => '<ul>' + items.map((text) => `<li>${escapeText(text)}</li>`).join('') + '</ul>';
  const escapeText = (text) => text.replace(/[&<>"']/g, (char) => `&#${char.charCodeAt(0)};`);
  // Every app's content is built once, layered in the same cell; showing an app only switches which layer is on.
  for (const [id, field] of [['from-keep', 'keep'], ['from-gain', 'gain'], ['from-miss', 'miss']]) {
    document.getElementById(id).innerHTML = apps.map((app) => listOf(app[field])).join('');
  }
  document.getElementById('from-move').innerHTML = apps.map((app) => `<p>${escapeText(app.move)}</p>`).join('');
  const layerGroups = [...document.querySelectorAll('#compare .layers')];
  pick.innerHTML = apps.map((app, index) => `<button type="button" role="tab" id="pick-${index}" aria-controls="from">${app.name}</button>`).join('');
  const tabs = [...pick.querySelectorAll('button')];
  const tableRows = [...document.querySelectorAll('.cmp tr')];
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let shown = -1;
  let nameTimer = null;
  const widthOf = (name) => { nameMeasure.textContent = name; return nameMeasure.getBoundingClientRect().width; };
  // The old name rises and fades, the slot eases to the new name's width, then the new name rises into place.
  const showName = (name) => {
    clearTimeout(nameTimer);
    if (reducedMotion || shown === -1) { nameSlot.textContent = name; nameSlot.style.width = ''; return; }
    nameSlot.style.width = nameSlot.getBoundingClientRect().width + 'px';
    nameSlot.classList.add('out');
    nameTimer = setTimeout(() => {
      nameSlot.classList.remove('out');
      nameSlot.classList.add('in');
      nameSlot.textContent = name;
      nameSlot.style.width = widthOf(name) + 'px';
      void nameSlot.offsetWidth;
      nameSlot.classList.remove('in');
      nameTimer = setTimeout(() => { nameSlot.style.width = ''; }, 400);
    }, 200);
  };
  const showApp = (index) => {
    if (index === shown) return;
    showName(apps[index].name);
    shown = index;
    for (const group of layerGroups) [...group.children].forEach((layer, layerIndex) => layer.classList.toggle('on', layerIndex === index));
    tabs.forEach((tab, tabIndex) => { tab.setAttribute('aria-selected', String(tabIndex === index)); tab.tabIndex = tabIndex === index ? 0 : -1; });
    for (const row of tableRows) [...row.children].forEach((cell, cellIndex) => cell.classList.toggle('chosen', cellIndex === apps[index].column));
  };
  // Until the visitor picks an app, the name in the title cycles through them, and the panel follows it.
  const cycle = reducedMotion ? null : setInterval(() => showApp((shown + 1) % apps.length), 3200);
  const choose = (index) => { clearInterval(cycle); showApp(index); };
  tabs.forEach((tab, index) => tab.addEventListener('click', () => choose(index)));
  pick.addEventListener('keydown', (event) => {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!step) return;
    const next = (shown + step + apps.length) % apps.length;
    choose(next); tabs[next].focus();
  });
  showApp(0);
  const allToggle = document.getElementById('all-toggle');
  const allTable = document.getElementById('all');
  allToggle.addEventListener('click', () => {
    const open = allTable.hidden;
    allTable.hidden = !open;
    allToggle.setAttribute('aria-expanded', String(open));
    allToggle.firstChild.textContent = open ? 'Hide the full comparison' : 'Compare all apps';
  });
}
