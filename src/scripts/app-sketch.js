{
  // The app sketch: a click on a document in the sidebar opens it. On the whiteboard, a click selects an
  // element, a drag moves it, and the arrows follow what they join. Two fingers on the trackpad move the
  // board, a pinch zooms it, and a drag on the bare board moves it too.
  const windowFrame = document.getElementById('win');
  const mainArea = document.getElementById('main');
  const crumb = document.getElementById('crumb');
  const docButtons = [...document.querySelectorAll('.doc[data-doc]')];
  const kinds = { welcome: 'page', reading: 'database', garden: 'whiteboard' };
  const openDocument = (button) => {
    const name = button.dataset.doc;
    for (const other of docButtons) other.setAttribute('aria-current', String(other === button));
    for (const view of document.querySelectorAll('.view')) view.classList.toggle('on', view.dataset.view === name);
    // The window follows the kind too: over a whiteboard, the sidebar stands in pills.
    mainArea.dataset.kind = windowFrame.dataset.kind = kinds[name];
    crumb.replaceChildren(button.querySelector('.ic').cloneNode(true), document.createTextNode(button.lastChild.textContent.trim()));
    if (name !== 'garden') selectElement(null);
  };
  for (const button of docButtons) button.addEventListener('click', () => openDocument(button));

  const board = document.getElementById('board');
  const world = document.getElementById('world');
  const zoomButton = document.getElementById('zoom');
  const elements = [...board.querySelectorAll('.el')];
  const arrows = [...board.querySelectorAll('.link')];

  // The selected element gets an outline and four square handles, like the app's.
  let selectedElement = null;
  function selectElement(element) {
    if (selectedElement === element) return;
    if (selectedElement) {
      selectedElement.classList.remove('sel');
      for (const handle of selectedElement.querySelectorAll('.hd')) handle.remove();
    }
    selectedElement = element;
    if (!element) return;
    element.classList.add('sel');
    for (const corner of ['nw', 'ne', 'sw', 'se']) {
      const handle = document.createElement('i');
      handle.className = `hd ${corner}`;
      element.append(handle);
    }
  }

  // Where the line from an element's centre towards a point leaves the element, a little outside it.
  const exitPoint = (element, towards) => {
    const halfWidth = element.offsetWidth / 2;
    const halfHeight = element.offsetHeight / 2;
    const centre = { x: element.offsetLeft + halfWidth, y: element.offsetTop + halfHeight };
    const dx = towards.x - centre.x;
    const dy = towards.y - centre.y;
    const reach = element.classList.contains('ellipse')
      ? Math.hypot(dx / halfWidth, dy / halfHeight)
      : Math.max(Math.abs(dx) / halfWidth, Math.abs(dy) / halfHeight);
    const length = Math.hypot(dx, dy) || 1;
    const gap = 6;
    return {
      x: centre.x + dx / (reach || 1) + (dx / length) * gap,
      y: centre.y + dy / (reach || 1) + (dy / length) * gap,
    };
  };
  const centreOf = (element) => ({ x: element.offsetLeft + element.offsetWidth / 2, y: element.offsetTop + element.offsetHeight / 2 });

  // A curved arrow from one element to another, its head at the end and its label at the middle.
  const drawArrows = () => {
    for (const arrow of arrows) {
      const from = board.querySelector(`[data-id="${arrow.dataset.from}"]`);
      const to = board.querySelector(`[data-id="${arrow.dataset.to}"]`);
      const shown = from.offsetParent && to.offsetParent;
      arrow.style.display = shown ? '' : 'none';
      if (!shown) continue;
      const start = exitPoint(from, centreOf(to));
      const end = exitPoint(to, centreOf(from));
      const length = Math.hypot(end.x - start.x, end.y - start.y) || 1;
      const bend = length * 0.16;
      const control = {
        x: (start.x + end.x) / 2 - ((end.y - start.y) / length) * bend,
        y: (start.y + end.y) / 2 + ((end.x - start.x) / length) * bend,
      };
      const heading = Math.atan2(end.y - control.y, end.x - control.x);
      const wing = (turn) => `M${end.x} ${end.y}L${end.x - 9 * Math.cos(heading + turn)} ${end.y - 9 * Math.sin(heading + turn)}`;
      arrow.querySelector('path').setAttribute('d', `M${start.x} ${start.y}Q${control.x} ${control.y} ${end.x} ${end.y}${wing(0.5)}${wing(-0.5)}`);
      const label = arrow.querySelector('text');
      label.setAttribute('x', 0.25 * start.x + 0.5 * control.x + 0.25 * end.x);
      label.setAttribute('y', 0.25 * start.y + 0.5 * control.y + 0.25 * end.y - 7);
    }
  };
  new ResizeObserver(drawArrows).observe(board);

  // The view: where the board's origin is, and how far in. The dots behind follow it.
  const view = { x: 0, y: 0, zoom: 1 };
  const zoomRange = [0.4, 2.5];
  const applyView = () => {
    world.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.zoom})`;
    windowFrame.style.setProperty('--dot-size', 18 * view.zoom + 'px');
    windowFrame.style.setProperty('--pan-x', mainArea.offsetLeft + view.x + 9 * view.zoom + 'px');
    windowFrame.style.setProperty('--pan-y', mainArea.offsetTop + view.y + 9 * view.zoom + 'px');
    zoomButton.textContent = Math.round(view.zoom * 100) + ' %';
  };
  // Zooms so that the point under the pointer stays under it.
  const zoomAt = (clientX, clientY, wantedZoom) => {
    const boardBox = board.getBoundingClientRect();
    const zoom = Math.min(Math.max(wantedZoom, zoomRange[0]), zoomRange[1]);
    const localX = clientX - boardBox.left;
    const localY = clientY - boardBox.top;
    view.x = localX - ((localX - view.x) / view.zoom) * zoom;
    view.y = localY - ((localY - view.y) / view.zoom) * zoom;
    view.zoom = zoom;
    applyView();
  };
  zoomButton.addEventListener('click', () => {
    Object.assign(view, { x: 0, y: 0, zoom: 1 });
    applyView();
  });
  // A trackpad's two fingers arrive as wheel events, a pinch as wheel events with Ctrl (Safari: gestures).
  board.addEventListener('wheel', (event) => {
    event.preventDefault();
    const lines = event.deltaMode === 1 ? 16 : 1;
    if (event.ctrlKey) {
      zoomAt(event.clientX, event.clientY, view.zoom * Math.exp(-event.deltaY * lines * 0.01));
    } else {
      view.x -= event.deltaX * lines;
      view.y -= event.deltaY * lines;
      applyView();
    }
  }, { passive: false });
  let zoomWhenPinchStarted = 1;
  board.addEventListener('gesturestart', (event) => {
    event.preventDefault();
    zoomWhenPinchStarted = view.zoom;
  });
  board.addEventListener('gesturechange', (event) => {
    event.preventDefault();
    zoomAt(event.clientX, event.clientY, zoomWhenPinchStarted * event.scale);
  });

  let frontLayer = 3;
  for (const element of elements) {
    element.addEventListener('pointerdown', (event) => {
      selectElement(element);
      element.style.zIndex = element.classList.contains('section') ? 0 : ++frontLayer;
      const grabbedAtX = event.clientX;
      const grabbedAtY = event.clientY;
      const startLeft = element.offsetLeft;
      const startTop = element.offsetTop;
      element.setPointerCapture(event.pointerId);
      element.classList.add('drag');
      const follow = (move) => {
        // The board has no edge: the element goes where the pointer goes, whatever the zoom.
        element.style.left = startLeft + (move.clientX - grabbedAtX) / view.zoom + 'px';
        element.style.top = startTop + (move.clientY - grabbedAtY) / view.zoom + 'px';
        drawArrows();
      };
      const drop = () => {
        element.classList.remove('drag');
        element.removeEventListener('pointermove', follow);
        element.removeEventListener('pointerup', drop);
        element.removeEventListener('pointercancel', drop);
      };
      element.addEventListener('pointermove', follow);
      element.addEventListener('pointerup', drop);
      element.addEventListener('pointercancel', drop);
    });
  }
  // A press on the bare board lets go of the selection, and dragging it moves the board (not with a
  // finger, which scrolls the page).
  board.addEventListener('pointerdown', (event) => {
    if (event.target.closest('.el, .tools, .zoom')) return;
    selectElement(null);
    if (event.pointerType === 'touch') return;
    const startX = event.clientX - view.x;
    const startY = event.clientY - view.y;
    board.setPointerCapture(event.pointerId);
    board.classList.add('panning');
    const follow = (move) => {
      view.x = move.clientX - startX;
      view.y = move.clientY - startY;
      applyView();
    };
    const drop = () => {
      board.classList.remove('panning');
      board.removeEventListener('pointermove', follow);
      board.removeEventListener('pointerup', drop);
      board.removeEventListener('pointercancel', drop);
    };
    board.addEventListener('pointermove', follow);
    board.addEventListener('pointerup', drop);
    board.addEventListener('pointercancel', drop);
  });
  drawArrows();
}
