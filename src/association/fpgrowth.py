from itertools import combinations


class Node:
    __slots__ = ('item', 'count', 'parent', 'children', 'link')

    def __init__(self, item, parent):
        self.item, self.count, self.parent, self.children, self.link = item, 0, parent, {}, None


class FPTree:
    def __init__(self):
        self.root = Node(None, None)
        self.header = {}
        self.counts = {}

    def insert(self, path, count=1):
        node = self.root
        for item in path:
            child = node.children.get(item)
            if child is None:
                child = node.children[item] = Node(item, node)
                child.link, self.header[item] = self.header.get(item), child
            child.count += count
            self.counts[item] = self.counts.get(item, 0) + count
            node = child

    def single_path(self):
        path, node = [], self.root
        while node.children:
            if len(node.children) > 1:
                return None
            node = next(iter(node.children.values()))
            path.append((node.item, node.count))
        return path


def _build(paths, min_count, order):
    """paths: iterable of (items, count); keeps frequent items, ordered by global rank (lower id first)."""
    paths, totals = list(paths), {}
    for items, count in paths:
        for i in items:
            totals[i] = totals.get(i, 0) + count
    tree = FPTree()
    for items, count in paths:
        tree.insert(sorted((i for i in items if totals[i] >= min_count), key=order), count)
    return tree


def _mine(tree, suffix, min_count, max_len, out):
    single = tree.single_path()
    if single is not None:
        room = len(single) if max_len is None else min(len(single), max_len - len(suffix))
        for r in range(1, room + 1):
            for combo in combinations(single, r):
                out[tuple(sorted([i for i, _ in combo] + list(suffix)))] = min(c for _, c in combo)
        return
    for item in sorted(tree.counts, key=lambda i: tree.counts[i]):
        count = tree.counts[item]
        if count < min_count:
            continue
        itemset = suffix + (item,)
        out[tuple(sorted(itemset))] = count
        if max_len is not None and len(itemset) >= max_len:
            continue
        paths, node = [], tree.header[item]
        while node is not None:
            prefix, parent = [], node.parent
            while parent.item is not None:
                prefix.append(parent.item)
                parent = parent.parent
            if prefix:
                paths.append((prefix, node.count))
            node = node.link
        cond = _build(paths, min_count, order=lambda i: i)
        if cond.root.children:
            _mine(cond, itemset, min_count, max_len, out)


def fpgrowth(db, min_support, max_len=None):
    """FP-Growth with header-table links and single-path shortcut. Same output contract as apriori()."""
    min_count = db.min_count(min_support)
    tree = _build(((b, 1) for b in db.baskets), min_count, order=lambda i: i)
    out = {}
    _mine(tree, (), min_count, max_len, out)
    return out
