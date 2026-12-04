  // ==================================================================
  // 手元(IndexedDB)と Confluence の同期
  //  ・画面はこの PC の IndexedDB に保存した内容からすぐ表示する(Confluence の分割データは読まない)
  //  ・Confluence 側の保存先は「データ用のページ」(SYNC_PAGE_ID)の Content Property。ボードのページは軽いまま
  //  ・開いたときはデータ用ページの索引(1個だけ)を読み、最終の同期(rev)が手元の記録と違うときだけ全部を読み直す
  //  ・変更はまず IndexedDB に書き、すぐ後ろで Confluence に送る。送れなかった分は次に開いたときに送り直す
  //  ・別の PC で先に更新されていたら、読み直したうえに手元の変更(追加・編集・削除)を重ねてから送る
  // ==================================================================
  var RBSync = (function () {
    var DB_NAME = 'reference-board', OS = 'boards';
    var dbp = null;
    function db() {
      if (dbp) return dbp;
      dbp = new Promise(function (resolve, reject) {
        if (!window.indexedDB) { reject(new Error('IndexedDB が使えません')); return; }
        var r = indexedDB.open(DB_NAME, 1);
        r.onupgradeneeded = function () { if (!r.result.objectStoreNames.contains(OS)) r.result.createObjectStore(OS); };
        r.onsuccess = function () { resolve(r.result); };
        r.onerror = function () { reject(r.error); };
        r.onblocked = function () { reject(new Error('IndexedDB を開けません(別のタブを閉じてください)')); };
      });
      dbp.catch(function () { dbp = null; });
      return dbp;
    }
    async function idbGet(k) {
      try {
        var d = await db();
        return await new Promise(function (res, rej) { var q = d.transaction(OS).objectStore(OS).get(k); q.onsuccess = function () { res(q.result || null); }; q.onerror = function () { rej(q.error); }; });
      } catch (e) { console.warn('[reference-board] IndexedDB', e); return null; }
    }
    async function idbSet(k, v) {
      try {
        var d = await db();
        await new Promise(function (res, rej) { var t = d.transaction(OS, 'readwrite'); t.objectStore(OS).put(v, k); t.oncomplete = function () { res(); }; t.onerror = function () { rej(t.error); }; t.onabort = function () { rej(t.error); }; });
        return true;
      } catch (e) { console.warn('[reference-board] IndexedDB', e); return false; }
    }
    function newRev() { return Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8); }
    function byCreated(a, b) { return String(a.createdAt || '').localeCompare(String(b.createdAt || '')); }
    function union(a, b) { var out = (a || []).slice(); (b || []).forEach(function (t) { if (out.indexOf(t) < 0) out.push(t); }); return out; }
    // 同期済みの状態(mirror)から手元(local)への変更: 追加・編集した項目と、消した ID
    function diff(mirror, local) {
      var m = new Map(mirror.map(function (x) { return [x.id, JSON.stringify(x)]; }));
      var lids = new Set(local.map(function (x) { return x.id; }));
      return {
        up: local.filter(function (x) { return m.get(x.id) !== JSON.stringify(x); }),
        del: mirror.filter(function (x) { return !lids.has(x.id); }).map(function (x) { return x.id; })
      };
    }
    function rebase(remote, p) {
      var map = new Map(remote.map(function (x) { return [x.id, x]; }));
      p.del.forEach(function (id) { map.delete(id); });
      p.up.forEach(function (x) { map.set(x.id, x); });
      return Array.from(map.values()).sort(byCreated);
    }

    // o: { pageId: データ用ページ, key, shards, fetch, cacheKey, legacyPageId: 以前データを置いていたページ(移行元) }
    function create(o) {
      var store = LCStore.create(o.pageId, o.key, o.fetch, o.shards);
      var rec = null;          // { mirror: { items, tags, rev, updatedAt, state }, local: { items, tags } | null, savedAt }
      var pushing = null, again = false, lastError = null;
      function view() { var s = rec.local || rec.mirror; return { items: s.items.slice(), tags: s.tags ? s.tags.slice() : null, meta: store.meta() }; }
      function save() { rec.savedAt = new Date().toISOString(); return idbSet(o.cacheKey, rec); }
      function adopt(data) {
        rec = rec || {};
        rec.mirror = { items: data.items, tags: data.tags, rev: (data.meta && data.meta.rev) || '', updatedAt: (data.meta && data.meta.updatedAt) || '', state: store.exportState() };
      }
      async function stampRev(base) {
        var rev = newRev(), now = new Date().toISOString(), raced = false;
        await store.mutateMeta(function (m) { if ((m.rev || '') !== (base || '')) raced = true; m.rev = rev; m.updatedAt = now; m.schema = 2; m.shards = store.shards; });
        // 自分の確認から書き込みまでの間に別の PC が書いていたら、その分を取りこぼさないよう次は読み直す
        return { rev: raced ? '' : rev, updatedAt: now };
      }

      // 1) この PC の IndexedDB から。無ければ null
      async function openLocal() {
        var r = await idbGet(o.cacheKey);
        if (!r || !r.mirror || !Array.isArray(r.mirror.items)) return null;
        rec = r;
        store.importState(rec.mirror.state, rec.mirror.items);
        return view();
      }

      // 2) データ用ページの索引だけを読み、最終の同期が違えば全部を読み直す
      async function refresh(canWrite) {
        var meta = await store.peekMeta();
        if (rec && meta && meta.rev && meta.rev === rec.mirror.rev) {
          if (rec.local && canWrite) runPush().catch(function () {});
          return { changed: false, data: view() };
        }
        if (!meta && o.legacyPageId && !(rec && rec.mirror.items.length)) {
          if (canWrite) {
            var moved = await migrateLegacy();
            if (moved !== null) return { changed: true, data: view(), migrated: moved };
          } else {
            // 本人がまだ移していないときは、閲覧する人には元のページのデータを見せる
            var od = await LCStore.create(o.legacyPageId, o.key, o.fetch, o.shards).load();
            rec = { mirror: { items: od.items, tags: od.tags, rev: '', updatedAt: '', state: {} }, local: null };
            await save();
            return { changed: true, data: view() };
          }
        }
        var p = rec && rec.local ? diff(rec.mirror.items, rec.local.items) : null, lt = rec && rec.local && rec.local.tags;
        var data = await store.load();
        adopt(data);
        rec.local = p && (p.up.length || p.del.length) ? { items: rebase(data.items, p), tags: union(data.tags, lt) } : null;
        if (canWrite && !rec.mirror.rev && (data.items.length || meta)) {
          // 以前の版で保存したデータには同期の印が無いので付ける(次からは索引だけで済む)
          var st = await stampRev(''); rec.mirror.rev = st.rev; rec.mirror.updatedAt = st.updatedAt; rec.mirror.state = store.exportState();
        }
        await save();
        if (rec.local && canWrite) runPush().catch(function () {});
        return { changed: true, data: view() };
      }

      // 以前ボードのページ自体に置いていたデータを、データ用ページへ移す(元のデータは残す)
      async function migrateLegacy() {
        var old = LCStore.create(o.legacyPageId, o.key, o.fetch, o.shards);
        var data = await old.load();
        if (!data.items.length && !(data.meta && Object.keys(data.meta).length)) return null;
        await store.load();
        if (data.items.length) await store.sync(data.items, data.tags || []);
        var keep = data.meta && data.meta.pinterest;
        await store.mutateMeta(function (m) { if (keep) m.pinterest = keep; m.migratedFrom = String(o.legacyPageId); m.migratedAt = new Date().toISOString(); m.legacyCleared = false; });
        var st = await stampRev('');
        adopt({ items: data.items.slice().sort(byCreated), tags: data.tags, meta: { rev: st.rev, updatedAt: st.updatedAt } });
        rec.local = null;
        await save();
        return data.items.length;
      }
      async function clearLegacy() {
        if (!o.legacyPageId) return 0;
        var n = await LCStore.create(o.legacyPageId, o.key, o.fetch, o.shards).destroy();
        await mutateMeta(function (m) { m.legacyCleared = true; });
        return n;
      }

      // 3) 変更: IndexedDB に書いてから Confluence に送る
      async function sync(items, tags) {
        if (!rec) adopt({ items: [], tags: tags, meta: {} });
        rec.local = { items: items.slice(), tags: tags ? tags.slice() : null };
        await save();
        return runPush();
      }
      var rebasedOnce = false;
      function runPush() {
        if (pushing) { again = true; return pushing; }
        rebasedOnce = false;
        pushing = (async function () {
          try { do { again = false; await push(); } while (again); lastError = null; return { rebased: rebasedOnce }; }
          catch (e) { lastError = e; throw e; }
          finally { pushing = null; }
        })();
        return pushing;
      }
      async function push() {
        if (!rec || !rec.local) return;
        var meta = await store.peekMeta(), rebased = false;
        if ((meta ? meta.rev || '' : '') !== (rec.mirror.rev || '') || (!meta && rec.mirror.items.length)) {
          rebased = true;
          var p = diff(rec.mirror.items, rec.local.items), lt = rec.local.tags;
          adopt(await store.load());
          rec.local = { items: rebase(rec.mirror.items, p), tags: union(rec.mirror.tags, lt) };
        }
        var target = rec.local;
        if (rebased) rebasedOnce = true;
        await store.sync(target.items, target.tags);
        var st = await stampRev(rec.mirror.rev);
        rec.mirror = { items: target.items, tags: target.tags, rev: st.rev, updatedAt: st.updatedAt, state: store.exportState() };
        if (rec.local === target) rec.local = null;
        await save();
      }

      // 追加画面用: ボードの手元の記録が最新なら差分として送り、そうでなければ足すだけ送ってボード側に読み直してもらう
      async function addItems(newItems, tags) {
        if (!rec) await openLocal();
        var meta = await store.peekMeta();
        if (rec && meta && meta.rev && meta.rev === rec.mirror.rev) {
          var cur = rec.local || rec.mirror;
          return sync(cur.items.concat(newItems).sort(byCreated), union(cur.tags, tags));
        }
        await store.addItems(newItems, tags);
        await stampRev(meta ? meta.rev : '');
        if (rec) { rec.mirror.rev = ''; await save(); }
      }

      async function mutateMeta(fn) {
        var r = await store.mutateMeta(fn);
        if (rec) { rec.mirror.state = store.exportState(); await save(); }
        return r;
      }
      function status() {
        return { updatedAt: rec ? rec.mirror.updatedAt : '', pending: !!(rec && rec.local), error: lastError, hasCache: !!rec };
      }
      return { openLocal: openLocal, refresh: refresh, sync: sync, addItems: addItems, mutateMeta: mutateMeta, clearLegacy: clearLegacy,
        usage: store.usage, meta: store.meta, status: status, view: function () { return rec ? view() : null; }, flush: function () { return rec && rec.local ? runPush() : Promise.resolve(); } };
    }
    return { create: create };
  })();
