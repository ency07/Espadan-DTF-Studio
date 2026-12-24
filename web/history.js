// The states of the settings, to step back and forth between them.
export function createHistory(limit = 40) {
  let states = [], at = -1;
  const read = () => JSON.parse(states[at]);
  return {
    get canUndo() { return at > 0; },
    get canRedo() { return at < states.length - 1; },
    record(state) {
      const text = JSON.stringify(state);
      if (text === states[at]) return;
      states = [...states.slice(0, at + 1), text].slice(-limit);
      at = states.length - 1;
    },
    undo() { if (at <= 0) return null; at--; return read(); },
    redo() { if (at >= states.length - 1) return null; at++; return read(); },
    clear() { states = []; at = -1; },
  };
}
