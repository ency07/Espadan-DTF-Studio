// The work in progress, kept in this browser (or in the PC window). Nothing is uploaded.
function store(mode, work) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('espadan-proyecto', 1);
    open.onupgradeneeded = () => open.result.createObjectStore('partes');
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const tx = open.result.transaction('partes', mode);
      const request = work(tx.objectStore('partes'));
      tx.oncomplete = () => { open.result.close(); resolve(request.result); };
      tx.onerror = tx.onabort = () => { open.result.close(); reject(tx.error); };
    };
  });
}

export const get = name => store('readonly', s => s.get(name));
export const put = (name, value) => store('readwrite', s => s.put(value, name));
export const drop = name => store('readwrite', s => s.delete(name));
