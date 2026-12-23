// The user's own textures, kept in this browser (or in the PC window). Nothing is uploaded.
function store(mode, work) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('espadan-texturas', 1);
    open.onupgradeneeded = () => open.result.createObjectStore('texturas', { keyPath: 'name' });
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const tx = open.result.transaction('texturas', mode);
      const request = work(tx.objectStore('texturas'));
      tx.oncomplete = () => { open.result.close(); resolve(request.result); };
      tx.onerror = tx.onabort = () => { open.result.close(); reject(tx.error); };
    };
  });
}

export const names = () => store('readonly', s => s.getAllKeys());
export const get = name => store('readonly', s => s.get(name));
export const save = (name, blob) => store('readwrite', s => s.put({ name, blob }));
export const remove = name => store('readwrite', s => s.delete(name));
