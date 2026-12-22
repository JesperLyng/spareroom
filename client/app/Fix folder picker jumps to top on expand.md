# Fix: folder picker jumps to top on expand

Dec 22, 2026 · @Jesper

## Task

Stop the “Choose folders...” tree from jumping to the top when a nested folder is expanded. The code is in `client/app/static/index.html` (a single static page using Tailwind).

## Reproduce

1. Open the app at `http://localhost:8420/` and click **Choose folders...**.
2. Scroll to `Documents` and expand it. The list stays in place.
3. Scroll down and expand a subfolder, for example `EAGLE`.
4. **Actual:** the list jumps to the top. **Expected:** the clicked row stays where it was.

## Cause

- `renderTree()` clears `#picker-list` and rebuilds the whole tree on every click.
- `node()` loads the children of open folders later, in `.then()`.
- `scrollToAnchor()` runs before nested rows exist, so it cannot find the clicked row.
- Direct children of the root work because they are appended before `scrollToAnchor()` runs.

## Required fix

Build the complete tree off-screen, then swap it into `#picker-list` in one step. Cache folder listings. The code below is a suggested, untested implementation.

```js
const dirCache = new Map();   // call dirCache.clear() in pickerOpen()

function browse(path) {
  if (!dirCache.has(path))
    dirCache.set(path, api("/api/browse?path=" + encodeURIComponent(path)));
  return dirCache.get(path);
}
```

In `renderTree()`, keep the `rootRow` setup but remove `list.innerHTML = ""` and `list.appendChild(rootRow)`. Replace the fetch, the child loop and the `scrollToAnchor()` call with:

```js
const d = await browse(treeRoot);
const children = await Promise.all((d.dirs || []).map(dir => node(dir, 1)));
list.replaceChildren(rootRow, ...children);
list.scrollTop = scrollTop;   // saved at the top of renderTree()
scrollToAnchor();
```

Make `node()` an `async function` and replace its `if (isOpen && dir.has_children)` block with:

```js
if (isOpen && dir.has_children) {
  const cd = await browse(dir.path);
  wrap.append(...await Promise.all((cd.dirs || []).map(c => node(c, depth + 1))));
}
```

## Acceptance checks

- [ ] Expanding or collapsing a folder at any depth leaves the clicked row in place.
- [ ] Ticking or unticking a nested folder leaves the scroll position unchanged.
- [ ] The list does not flash empty during a re-render.
- [ ] Reopening the dialog fetches fresh folder listings.
- [ ] Selection, exclusion and partial checkbox states behave as before.
