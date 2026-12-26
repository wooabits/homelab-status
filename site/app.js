// Reads status.json every 10 seconds. It never shows a number that wasn't measured.
const $ = id => document.getElementById(id);
const make = (tag, text) => Object.assign(document.createElement(tag), { textContent: text ?? '' });

function bar(name, value) {
  const label = make('label');
  label.append(make('span', name), make('b', `${Math.round(value)}%`));
  const p = make('progress');
  p.max = 100;
  p.value = value;
  p.setAttribute('aria-label', name);
  return [label, p];
}

function show(d, age) {
  $('age').textContent = age < 60 ? 'Updated just now.' : `Last reading was ${Math.round(age / 60)} min ago.`;
  $('nodes').replaceChildren(...Object.entries(d.nodes).map(([id, n]) => {
    const box = make('div');
    box.append(make('h2', n.up ? id : `${id}, offline`), ...(n.up ? [...bar('Processor', n.cpu), ...bar('Memory', n.ram)] : []));
    return box;
  }));
  $('services').replaceChildren(...Object.entries(d.services).map(([id, up]) => {
    const li = make('li');
    li.append(make('span', id), make('b', up ? 'Online' : 'Offline'));
    return li;
  }));
}

async function poll() {
  try {
    const r = await fetch('status.json', { cache: 'no-store' });
    if (!r.ok) throw new Error(r.status);
    const d = await r.json();
    const now = Date.parse(r.headers.get('date')) || Date.now();   // the server's clock, not the visitor's
    const age = Math.max(0, now / 1000 - d.at);
    if (age > 600) throw new Error('too old');
    show(d, age);
  } catch {
    $('age').textContent = 'No fresh readings right now. Trying again every 10 seconds.';
    $('nodes').replaceChildren();
    $('services').replaceChildren();
  }
}
poll();
setInterval(poll, 10000);
