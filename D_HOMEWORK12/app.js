/* 화면 표시: 데이터 생성은 sim.js, 경보 판정과 canvas 표현은 이 파일. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const rules = [{
    key: 'depth',
    name: '얕은 수심',
    unit: 'm',
    test: v => v < 20
  }, {
    key: 'windSpeed',
    name: '강풍',
    unit: 'm/s',
    test: v => v > 20
  }, {
    key: 'coolant',
    name: '엔진 과열',
    unit: '℃',
    test: v => v > 90
  }, {
    key: 'fuel',
    name: '연료 부족',
    unit: '%',
    test: v => v < 20
  }];
  let paused = false,
    data = ShipSim.snapshot(),
    events = [],
    active = new Set(),
    nextId = 0;
  const alarmItems = new Map(); // 경보 id → 화면의 li 요소
  const formatTime = date => date.toLocaleTimeString('ko-KR', {
    hour12: false
  });
  // 도착이 자정을 넘길 수 있으므로 ETA에는 날짜도 함께 표시한다.
  const formatDateTime = date => date.toLocaleString('ko-KR', {
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  });

  function metric(key, value, unit, digits = 1) {
    $(key).replaceChildren(document.createTextNode(value.toFixed(digits) + ' '));
    const span = document.createElement('span');
    span.textContent = unit;
    $(key).append(span);
  }

  function evaluateAlarms(d) {
    for (const rule of rules) {
      const dangerous = rule.test(d[rule.key]);
      $(rule.key).classList.toggle('danger', dangerous);
      if (dangerous && !active.has(rule.key)) {
        events.unshift({
          id: ++nextId,
          key: rule.key,
          name: rule.name,
          value: d[rule.key],
          unit: rule.unit,
          time: new Date(),
          ack: false,
          resolved: false
        });
        active.add(rule.key);
      }
      if (!dangerous && active.has(rule.key)) {
        active.delete(rule.key);
        const event = events.find(e => e.key === rule.key && !e.resolved);
        if (event) event.resolved = true;
      }
    }
    events = events.slice(0, 100);
  }

  function createAlarmItem(event) {
    const li = document.createElement('li');
    const title = document.createElement('strong');
    title.textContent = event.name;
    const button = document.createElement('button');
    button.setAttribute('aria-label', `${event.name} ${formatTime(event.time)} 경보 확인`);
    button.onclick = () => {
      event.ack = true;
      renderAlarms(data);
    };
    const detail = document.createElement('span');
    detail.className = 'alarm-detail';
    li.append(button, title, detail);
    return { li, button, detail };
  }

  // 목록을 매초 새로 만들면 확인 버튼의 키보드 포커스가 사라진다.
  // 그래서 이미 있는 항목은 글자만 고치고, 새 경보만 추가한다.
  function renderAlarms(d) {
    const list = $('alarms');
    $('alarm-count').textContent = active.size ? `진행 중 ${active.size}건` : '현재 정상';
    $('alarm-empty').hidden = events.length > 0;
    for (const [id, item] of alarmItems) {
      if (!events.some(e => e.id === id)) {
        item.li.remove();
        alarmItems.delete(id);
      }
    }
    events.forEach((event, index) => {
      if (!alarmItems.has(event.id)) alarmItems.set(event.id, createAlarmItem(event));
      const { li, button, detail } = alarmItems.get(event.id);
      li.classList.toggle('ack', event.ack);
      button.textContent = event.ack ? '확인 완료' : '확인';
      // disabled로 바꾸면 포커스가 빠지므로 aria-disabled로 '확인 완료' 상태를 알린다.
      button.setAttribute('aria-disabled', String(event.ack));
      detail.textContent = `${formatTime(event.time)} · 발생값 ${event.value.toFixed(1)} ${event.unit} · ${event.resolved?'정상 복귀':`현재 ${d[event.key].toFixed(1)} ${event.unit}`}`;
      if (list.children[index] !== li) list.insertBefore(li, list.children[index] || null);
    });
  }

  function canvasContext(id) {
    const canvas = $(id),
      rect = canvas.getBoundingClientRect(),
      ratio = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.round(rect.width * ratio));
    canvas.height = Math.max(1, Math.round(rect.height * ratio));
    const ctx = canvas.getContext('2d');
    ctx.scale(ratio, ratio);
    return {
      ctx,
      w: rect.width,
      h: rect.height
    };
  }

  function drawMap(d) {
    const {
      ctx: c,
      w,
      h
    } = canvasContext('map');
    const pad = {
      l: 55,
      r: 25,
      t: 25,
      b: 28
    };
    const point = p => [pad.l + (p.lon - 127.55) / 1.75 * (w - pad.l - pad.r), h - pad.b - (p.lat - 34.30) / .95 * (h - pad.t - pad.b)];
    c.fillStyle = '#0b1d2b';
    c.fillRect(0, 0, w, h);
    c.font = '11px Malgun Gothic';
    c.strokeStyle = '#284151';
    c.lineWidth = 1;
    for (let lon = 127.6; lon <= 129.3; lon += .3) {
      const x = point({
        lat: 34.3,
        lon
      })[0];
      c.beginPath();
      c.moveTo(x, pad.t);
      c.lineTo(x, h - pad.b);
      c.stroke();
      c.fillStyle = '#96aebf';
      c.textAlign = 'center';
      c.fillText(lon.toFixed(1) + '°', x, h - 7);
    }
    for (let lat = 34.4; lat <= 35.2; lat += .2) {
      const y = point({
        lat,
        lon: 127.55
      })[1];
      c.beginPath();
      c.moveTo(pad.l, y);
      c.lineTo(w - pad.r, y);
      c.stroke();
      c.fillStyle = '#96aebf';
      c.textAlign = 'right';
      c.fillText(lat.toFixed(1) + '°', pad.l - 8, y + 4);
    }

    function line(points, color, dash) {
      c.strokeStyle = color;
      c.lineWidth = 2;
      c.setLineDash(dash);
      c.beginPath();
      points.forEach((p, i) => {
        const [x, y] = point(p);
        if (i === 0) c.moveTo(x, y);
        else c.lineTo(x, y);
      });
      c.stroke();
      c.setLineDash([]);
    }
    line(ShipSim.route, '#9baabe', [6, 6]);
    line(d.track, '#50dbc7', []);
    ShipSim.route.forEach((p, i) => {
      const [x, y] = point(p);
      c.fillStyle = '#b7c9d8';
      c.beginPath();
      c.arc(x, y, 3, 0, 2 * Math.PI);
      c.fill();
      c.textAlign = i === 0 ? 'right' : 'left';
      c.fillText(p.name, x + (i === 0 ? -9 : 8), y - 9);
    });
    const [x, y] = point(d);
    c.save();
    c.translate(x, y);
    c.rotate(d.heading * Math.PI / 180);
    c.fillStyle = '#50dbc7';
    c.strokeStyle = '#edf5ff';
    c.lineWidth = 1;
    c.beginPath();
    c.moveTo(0, -13);
    c.lineTo(8, 10);
    c.lineTo(0, 6);
    c.lineTo(-8, 10);
    c.closePath();
    c.fill();
    c.stroke();
    c.restore();
    c.fillStyle = '#a9bfd2';
    c.textAlign = 'right';
    c.fillText('북 ↑', w - 12, 16);
  }

  function drawTrends(d) {
    const {
      ctx: c,
      w,
      h
    } = canvasContext('trends');
    c.clearRect(0, 0, w, h);
    c.font = '10px Malgun Gothic';
    const left = 41,
      right = w - 10,
      top = 22,
      bottom = h - 20,
      mid = (top + bottom) / 2,
      gap = 18;

    function chart(key, min, max, y1, y2, color, dash, title) {
      c.fillStyle = color;
      c.textAlign = 'left';
      c.fillText(title, left, y1 - 9);
      [min, (min + max) / 2, max].forEach(value => {
        const y = y2 - (value - min) / (max - min) * (y2 - y1);
        c.strokeStyle = '#294158';
        c.setLineDash([]);
        c.beginPath();
        c.moveTo(left, y);
        c.lineTo(right, y);
        c.stroke();
        c.fillStyle = '#a9bfd2';
        c.textAlign = 'right';
        c.fillText(String(value), left - 7, y + 3);
      });
      c.strokeStyle = color;
      c.lineWidth = 2;
      c.setLineDash(dash);
      c.beginPath();
      d.history.forEach((sample, i) => {
        const x = left + (59 - d.history.length + 1 + i) / 59 * (right - left),
          y = y2 - (sample[key] - min) / (max - min) * (y2 - y1);
        if (i === 0) c.moveTo(x, y);
        else c.lineTo(x, y);
      });
      c.stroke();
      c.setLineDash([]);
    }
    chart('speed', 0, 18, top, mid - gap / 2, '#50dbc7', [], '실선 · 속력 (노트)');
    chart('consumption', 180, 240, mid + gap, bottom, '#ffbd70', [5, 3], '점선 · 연료 소모량 (L/h)');
    c.fillStyle = '#a9bfd2';
    c.textAlign = 'left';
    c.fillText('−59초', left, h - 3);
    c.textAlign = 'right';
    c.fillText('현재', right, h - 3);
  }

  function render(d) {
    $('clock').textContent = new Date().toLocaleString('ko-KR', {
      hour12: false
    });
    $('latitude').textContent = d.lat.toFixed(5) + '° N';
    $('longitude').textContent = d.lon.toFixed(5) + '° E';
    for (const [key, unit, digits] of [
        ['speed', '노트', 1],
        ['course', '°', 1],
        ['heading', '°', 1],
        ['windDirection', '°', 0],
        ['windSpeed', 'm/s', 1],
        ['wave', 'm', 1],
        ['depth', 'm', 1],
        ['waterTemp', '℃', 1],
        ['pressure', 'hPa', 0],
        ['rpm', 'RPM', 0],
        ['consumption', 'L/h', 1],
        ['coolant', '℃', 1],
        ['fuel', '%', 1]
      ]) metric(key, d[key], unit, digits);
    $('wind-arrow').style.transform = `rotate(${d.windDirection}deg)`;
    $('fuelbar').value = d.fuel;
    $('fuelbar').textContent = d.fuel.toFixed(1) + '%';
    $('distance').textContent = `${d.nextName} · ${d.nextDistance.toFixed(2)} 해리`;
    $('eta').textContent = d.arrived ? '도착 완료' : d.speed > 0 ? formatDateTime(new Date(Date.now() + d.remaining / d.speed * 3600000)) : '계산 대기';
    $('status').textContent = paused ? '일시 정지' : d.arrived ? '광양항 도착' : '1초 간격 갱신';
    evaluateAlarms(d);
    renderAlarms(d);
    drawMap(d);
    drawTrends(d);
  }
  $('pause').onclick = () => {
    paused = !paused;
    $('pause').textContent = paused ? '다시 시작' : '일시 정지';
    render(data);
  };
  $('reset').onclick = () => {
    data = ShipSim.reset();
    events = [];
    active.clear();
    paused = false;
    $('pause').textContent = '일시 정지';
    render(data);
  };
  setInterval(() => {
    if (!paused) data = ShipSim.step();
    render(data);
  }, 1000);
  new ResizeObserver(() => render(data)).observe(document.querySelector('main'));
  render(data);
})();
