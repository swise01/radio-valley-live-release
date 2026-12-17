/* Work receives the household projection. Calendar titles and raw notes stay off screen. */
(function () {
  'use strict';

  const central = 'America/Chicago';
  const get = id => document.getElementById(id);
  const dateFormat = new Intl.DateTimeFormat('en-US', {
    timeZone: central, weekday: 'short', month: 'short', day: 'numeric'
  });
  const weekdayFormat = new Intl.DateTimeFormat('en-US', {timeZone: central, weekday: 'long'});
  const timeFormat = new Intl.DateTimeFormat('en-US', {
    timeZone: central, hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
  });
  const dayKey = new Intl.DateTimeFormat('sv-SE', {timeZone: central});

  function dateFor(value) {
    if (!value) return null;
    const dayOnly = /^\d{4}-\d\d-\d\d$/.test(value);
    const date = new Date(dayOnly ? value + 'T12:00:00Z' : value);
    return Number.isFinite(date.getTime()) ? date : null;
  }

  function append(parent, tag, value) {
    const element = document.createElement(tag);
    element.textContent = value;
    parent.append(element);
    return element;
  }

  function setTime(id, date) {
    const element = get(id);
    element.textContent = date ? timeFormat.format(date) : 'Not posted';
    element.toggleAttribute('data-unavailable', !date);
  }

  function routeFor(shift) {
    if (Array.isArray(shift.routeStops) && shift.routeStops.length) return shift.routeStops.slice(0, 6);
    if (shift.splitCrew) return [];
    if (Array.isArray(shift.farmLoads) && shift.farmLoads.length) return shift.farmLoads.slice(0, 6);
    return shift.farm ? [{name: shift.farm}] : [];
  }

  function renderFarms(shift, target) {
    const farms = routeFor(shift).filter(farm => farm?.name);
    get('workRoute').hidden = farms.length === 0;
    for (const [index, farm] of farms.entries()) {
      const row = append(target, 'tr', '');
      const name = append(row, 'th', '');
      name.scope = 'row';
      append(name, 'span', String(index + 1)).className = 'work-route-order';
      append(name, 'span', farm.name);
      const context = [];
      if (farm.crew) context.push('Crew ' + farm.crew);
      if (farm.trailerDropped) context.push('Trailer dropped');
      if (farm.trailerSuggestedArrival) context.push('Suggested arrival ' + farm.trailerSuggestedArrival);
      if (context.length) append(name, 'small', context.join(' · ')).className = 'work-stop-context';
      const start = append(row, 'td', farm.scheduledLoadStart || '—');
      if (farm.requiredArrival) append(start, 'small', 'Arrive by ' + farm.requiredArrival).className = 'work-stop-context';
      append(row, 'td', Number.isInteger(farm.driveFromPlantMinutes) ? farm.driveFromPlantMinutes + ' min' : '—');
      append(row, 'td', Number.isInteger(farm.loads) ? farm.loads : '—');
    }
  }

  function renderAssignment(shift, target) {
    if (!shift.dly && !shift.dlySuggestedArrival && !shift.dlyStatus) return;
    target.hidden = false;
    const label = shift.dlyStatus === 'at farm' ? 'Dolly already at farm' :
      shift.dlyStatus === 'extra assignment' ? 'Extra assignment · DLY' : 'DLY note';
    append(target, 'strong', label);
    if (shift.dlyStatus === 'extra assignment' && shift.dlyPlacement) {
      append(target, 'span', shift.dlyPlacement === 'before shift' ? 'Before shift' : 'After shift');
    }
    if (shift.dly) append(target, 'span', shift.dly);
    if (shift.dlySuggestedArrival) append(target, 'span', 'Suggested arrival ' + shift.dlySuggestedArrival);
  }

  function showWeekGross(week) {
    const target = get('workWeekGross');
    target.textContent = '';
    target.removeAttribute('title');
    target.hidden = true;
    if (!Number.isInteger(week?.shiftCount) || week.shiftCount < 1) return false;
    const partial = week.estimates < week.shiftCount;
    if (Number.isInteger(week.totalCents)) {
      const usd = new Intl.NumberFormat('en-US', {style:'currency',currency:'USD',maximumFractionDigits:0});
      target.textContent = 'Week est. gross' + (partial ? ' (partial)' : '') + ' ~' + usd.format(week.totalCents / 100);
      const exact = new Intl.NumberFormat('en-US', {style:'currency',currency:'USD'});
      target.title = exact.format(week.totalCents / 100) + ' · ' + week.estimates + '/' + week.shiftCount + ' shifts';
    } else {
      target.textContent = 'Week est. gross unavailable';
    }
    target.hidden = false;
    return true;
  }

  function update(work, controls) {
    const now = new Date();
    const guest = document.body.classList.contains('guest-mode') || Boolean(controls?.guestRequired);
    get('workGuestClock').textContent = timeFormat.format(now);
    get('workGuestDate').textContent = dateFormat.format(now);

    const totals = get('workTotals');
    const farms = get('workFarms');
    const details = get('workDetails');
    const upcoming = get('workUpcoming');
    const assignment = get('workAssignment');
    for (const target of [totals, farms, details, upcoming, assignment]) target.replaceChildren();
    get('workHeading').textContent = '';
    get('workReport').textContent = '';
    get('workOff').textContent = '';
    get('workTimes').hidden = true;
    get('workUpcomingPanel').hidden = true;
    showWeekGross(null);
    get('workRoute').hidden = true;
    assignment.hidden = true;
    get('workStatus').textContent = '';
    if (guest) return;

    const status = work?.status;
    get('workStatus').dataset.state = work?.sample === true ? 'sample' : (status || 'unavailable');
    get('workStatus').textContent = work?.sample === true ? 'Sample calendar' :
      status === 'live' ? 'CALENDAR LIVE' :
      status === 'stale' ? 'LAST KNOWN SCHEDULE' : 'CALENDAR UNAVAILABLE';
    const shifts = (Array.isArray(work?.shifts) ? work.shifts : []).flatMap(shift => {
      const start = dateFor(shift?.start);
      return start ? [{shift, start, end: dateFor(shift.end)}] : [];
    });
    const hasWeekGross = showWeekGross(work?.weekGross);
    get('workFuturecastTitle').hidden = true;
    get('workUpcomingPanel').hidden = !hasWeekGross;
    const today = dayKey.format(now);
    const isWeekend = ['Saturday', 'Sunday'].includes(weekdayFormat.format(now));
    const monday = isWeekend && shifts.find(({start}) =>
      dayKey.format(start) >= today && weekdayFormat.format(start) === 'Monday');
    const featured = monday || shifts.find(({start}) => dayKey.format(start) === today) || shifts[0];
    if (!featured) {
      get('workHeading').textContent = 'No shift posted';
      return;
    }

    const {shift, start, end} = featured;
    const heading = dayKey.format(start) === today ? 'TODAY' : 'NEXT SHIFT';
    get('workHeading').textContent = heading + ' · ' + dateFormat.format(start) + (shift.allDay ? ' · ALL DAY' : '');
    get('workTimes').hidden = Boolean(shift.allDay);
    if (!shift.allDay) {
      setTime('workReport', start);
      setTime('workOff', end);
    }
    if (Number.isInteger(shift.loads)) append(totals, 'span', (shift.splitCrew ? 'Assigned loads ' : 'Total loads ') + shift.loads);
    if (shift.estimatedGross) append(totals, 'span', 'Estimated gross ' + shift.estimatedGross);
    renderFarms(shift, farms);

    if (!shift.routeStops && shift.farmStart) append(details, 'span', 'First farm ' + shift.farmStart);
    if (!shift.routeStops && Number.isInteger(shift.travelMinutes)) append(details, 'span', 'Travel ' + shift.travelMinutes + ' min');
    renderAssignment(shift, assignment);

    const following = shifts.filter(item => item !== featured && item.start >= start).slice(0, 3);
    get('workFuturecastTitle').hidden = following.length === 0;
    get('workUpcomingPanel').hidden = following.length === 0 && !hasWeekGross;
    for (const item of following) {
      const card = append(upcoming, 'article', '');
      card.className = 'work-next-row';
      append(card, 'strong', dateFormat.format(item.start));
      const hours = item.shift.allDay ? 'All day' : timeFormat.format(item.start) +
        (item.end ? ' → ' + timeFormat.format(item.end) : '');
      append(card, 'time', hours).dateTime = item.shift.start;
      const farms = routeFor(item.shift).filter(farm => farm?.name);
      if (farms.length) append(card, 'small', farms.map(farm => farm.name).join(' → '));
      if (Number.isInteger(item.shift.loads)) {
        const type = item.shift.splitCrew ? ' assigned ' : ' total ';
        append(card, 'small', item.shift.loads + type + (item.shift.loads === 1 ? 'load' : 'loads'))
          .className = 'work-next-loads';
      }
      if (item.shift.dlyStatus === 'extra assignment') {
        const placement = item.shift.dlyPlacement;
        const label = placement === 'before shift' ? 'Dolly before shift' :
          placement === 'after shift' ? 'Dolly after shift' : 'Extra dolly';
        append(card, 'small', label + (item.shift.dly ? ' · ' + item.shift.dly : ''))
          .className = 'work-next-dolly';
      }
    }
  }

  window.RVL_WORK = {update};
}());
