/* Keep imported guides separate from small profile preferences. */
globalThis.IRStore = (() => {
  function open() {
    return new Promise((resolve,reject) => {
      if (!globalThis.indexedDB) { reject(Error('Depolama desteklenmiyor.')); return; }
      const request = indexedDB.open('isrehberim-guides',1);
      const timer = setTimeout(() => reject(Error('Depolama zaman aşımı.')),4000);
      request.onupgradeneeded = () => request.result.createObjectStore('guides');
      request.onsuccess = () => { clearTimeout(timer); resolve(request.result); };
      request.onerror = () => { clearTimeout(timer); reject(request.error); };
    });
  }
  async function run(mode, action) {
    const db = await open();
    return new Promise((resolve,reject) => {
      const tx = db.transaction('guides',mode);
      const req = action(tx.objectStore('guides'));
      tx.oncomplete = () => { db.close(); resolve(req.result); };
      tx.onerror = tx.onabort = () => { db.close(); reject(tx.error || Error('Depolama başarısız.')); };
    });
  }
  return {
    read: () => run('readonly',s => s.get('imported')),
    write: rows => run('readwrite',s => s.put(rows,'imported')),
    clear: () => run('readwrite',s => s.delete('imported'))
  };
})();
