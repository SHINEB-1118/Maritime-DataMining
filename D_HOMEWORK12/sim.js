/* 기능02/가상 데이터: 센서 입력을 대체하는 재현 가능한 1초 시뮬레이션. */
(() => {
  'use strict';
  const route = [{
    name: '부산항',
    lat: 35.05,
    lon: 129.10
  }, {
    name: '거제 남쪽',
    lat: 34.60,
    lon: 128.75
  }, {
    name: '통영 남쪽',
    lat: 34.45,
    lon: 128.25
  }, {
    name: '남해 남쪽',
    lat: 34.50,
    lon: 127.90
  }, {
    name: '여수 동쪽',
    lat: 34.70,
    lon: 127.85
  }, {
    name: '광양항',
    lat: 34.90,
    lon: 127.75
  }];
  const rad = d => d * Math.PI / 180;

  function distance(a, b) {
    const h = Math.sin(rad(b.lat - a.lat) / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
    return 3440.065 * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h));
  }

  function bearing(a, b) {
    const d = rad(b.lon - a.lon);
    return (Math.atan2(Math.sin(d) * Math.cos(rad(b.lat)), Math.cos(rad(a.lat)) * Math.sin(rad(b.lat)) - Math.sin(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.cos(d)) * 180 / Math.PI + 360) % 360;
  }
  let state, target, track, history;

  function reset() {
    target = 1;
    track = [{
      ...route[0]
    }];
    history = [];
    state = {
      elapsed: 0,
      lat: route[0].lat,
      lon: route[0].lon,
      speed: 13.5,
      course: bearing(route[0], route[1]),
      heading: bearing(route[0], route[1]),
      windDirection: 210,
      windSpeed: 9,
      wave: 1.2,
      depth: 65,
      waterTemp: 18,
      pressure: 1013,
      rpm: 1050,
      consumption: 210,
      fuel: 78,
      coolant: 78,
      arrived: false
    };
    sample();
    return snapshot();
  }

  function sample() {
    history.push({
      second: state.elapsed,
      speed: state.speed,
      consumption: state.consumption
    });
    if (history.length > 60) history.shift();
  }

  function snapshot() {
    let remaining = state.arrived ? 0 : distance(state, route[target]);
    if (!state.arrived)
      for (let i = target; i < route.length - 1; i++) remaining += distance(route[i], route[i + 1]);
    return {
      ...state,
      nextName: state.arrived ? '광양항' : route[target].name,
      nextDistance: state.arrived ? 0 : distance(state, route[target]),
      remaining,
      track: track.map(p => ({
        ...p
      })),
      history: history.map(p => ({
        ...p
      }))
    };
  }

  function step() {
    const t = ++state.elapsed;
    state.speed = state.arrived ? 0 : 13.5 + 1.0 * Math.sin(t / 33) + .25 * Math.sin(t / 9);
    state.consumption = 210 + 12 * Math.sin(t / 33) + 4 * Math.sin(t / 11);
    state.rpm = 1050 + 35 * Math.sin(t / 33);
    state.fuel = Math.max(0, state.fuel - state.consumption / 3600 / 10000 * 100);
    state.windDirection = (210 + 18 * Math.sin(t / 50) + 360) % 360;
    state.windSpeed = 9 + 1.3 * Math.sin(t / 25);
    state.wave = 1.2 + .25 * Math.sin(t / 32);
    state.depth = 65 + 6 * Math.sin(t / 40);
    state.waterTemp = 18 + .4 * Math.sin(t / 90);
    state.pressure = 1013 + 2 * Math.sin(t / 150);
    state.coolant = 78 + 2 * Math.sin(t / 40);
    // 60초마다 8초 동안 수심 → 강풍 → 과열 순서로 이상값을 재현한다.
    if (t >= 60 && t % 60 < 8) {
      const type = (Math.floor(t / 60) - 1) % 3;
      if (type === 0) state.depth = 15;
      if (type === 1) state.windSpeed = 23;
      if (type === 2) state.coolant = 94;
    }
    if (!state.arrived) {
      let travel = state.speed / 3600;
      while (travel > 0 && !state.arrived) {
        const destination = route[target],
          length = distance(state, destination);
        state.course = bearing(state, destination);
        state.heading = (state.course + 1.5 * Math.sin(t / 18) + 360) % 360;
        if (travel >= length) {
          state.lat = destination.lat;
          state.lon = destination.lon;
          travel -= length;
          if (target === route.length - 1) {
            state.arrived = true;
            state.speed = 0;
          } else target++;
        } else {
          const fraction = travel / length;
          state.lat += (destination.lat - state.lat) * fraction;
          state.lon += (destination.lon - state.lon) * fraction;
          travel = 0;
        }
      }
      track.push({
        lat: state.lat,
        lon: state.lon
      });
      if (track.length > 3600) track.splice(1, 1);
    }
    sample();
    return snapshot();
  }
  window.ShipSim = {
    route,
    distance,
    bearing,
    reset,
    step,
    snapshot
  };
  reset();
})();
