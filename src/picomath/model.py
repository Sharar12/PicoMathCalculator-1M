"""Decoder-only transformer (plan Step 5). Input: request tokens + SEP +
command tokens; loss only on the command part (Step 6). Hard stop >1M params.
Loop variant: 3 blocks reused 3 times (~same weight count, 3x compute)."""
import re

import torch
import torch.nn as nn
import torch.nn.functional as F

MAX_PARAMS = 1_000_000
PAD, BOS, EOS, SEP, UNK = "<pad>", "<bos>", "<eos>", "<sep>", "<unk>"
SPECIALS = [PAD, BOS, EOS, SEP, UNK] + [f"N{i}" for i in range(1, 21)]
_TOKEN_RE = re.compile(r"N\d{1,2}|<[^>]+>|\s+|[^\s]")


def tokenize(text):
    """N12 is one token; a whitespace run is one ' ' token; else one character."""
    return [" " if t.isspace() else t for t in _TOKEN_RE.findall(text)]


class Vocab:
    def __init__(self, texts):
        chars = set()
        for t in texts:
            for tok in tokenize(t):
                if tok not in SPECIALS:
                    chars.add(tok)
        self.tokens = SPECIALS + sorted(chars)
        self.stoi = {t: i for i, t in enumerate(self.tokens)}
        self.itos = {i: t for t, i in self.stoi.items()}

    def __len__(self):
        return len(self.tokens)

    def encode(self, text):
        return [self.stoi.get(t, self.stoi[UNK]) for t in tokenize(text)]

    def decode(self, ids):
        out = []
        for i in ids:
            t = self.itos.get(int(i), UNK)
            if t in (PAD, BOS, EOS):
                if t == EOS:
                    break
                continue
            out.append(t)
        return detokenize(out)


def detokenize(tokens):
    s = "".join(tokens)
    s = re.sub(r" {2,}", " ", s)
    s = re.sub(r"\s+([,.;:!?%)\]}])", r"\1", s)
    return s.strip()


class Block(nn.Module):
    def __init__(self, d, heads, ff):
        super().__init__()
        self.ln1 = nn.LayerNorm(d)
        self.ln2 = nn.LayerNorm(d)
        self.attn = nn.MultiheadAttention(d, heads, batch_first=True)
        self.ff = nn.Sequential(nn.Linear(d, ff), nn.GELU(), nn.Linear(ff, d))

    def forward(self, x, mask):
        h = self.ln1(x)
        a, _ = self.attn(h, h, h, attn_mask=mask, need_weights=False)
        x = x + a
        return x + self.ff(self.ln2(x))


class PicoModel(nn.Module):
    def __init__(self, vocab_size, d=128, layers=5, heads=4, ff=336, max_len=512, looped=False):
        super().__init__()
        self.d, self.max_len, self.looped = d, max_len, looped
        n_blocks = 3 if looped else layers
        self.tok = nn.Embedding(vocab_size, d)
        self.pos = nn.Embedding(max_len, d)
        self.blocks = nn.ModuleList(Block(d, heads, ff) for _ in range(n_blocks))
        self.ln = nn.LayerNorm(d)
        self.head = nn.Linear(d, vocab_size, bias=False)
        self.head.weight = self.tok.weight  # tied embeddings
        self.apply(self._init)
        n = self.count_params()
        if n > MAX_PARAMS:
            raise RuntimeError(f"parameter count {n} exceeds {MAX_PARAMS}: shrink the model")
        self._n = n

    @staticmethod
    def _init(m):
        if isinstance(m, nn.Linear):
            nn.init.normal_(m.weight, std=0.02)
            if m.bias is not None:
                nn.init.zeros_(m.bias)
        elif isinstance(m, nn.Embedding):
            nn.init.normal_(m.weight, std=0.02)
        elif isinstance(m, nn.LayerNorm):
            nn.init.ones_(m.weight); nn.init.zeros_(m.bias)

    def count_params(self):
        return sum(p.numel() for p in self.parameters())

    def forward(self, ids):
        L = ids.size(1)
        x = self.tok(ids) + self.pos(torch.arange(L, device=ids.device)).unsqueeze(0)
        mask = torch.triu(torch.full((L, L), float("-inf"), device=ids.device), diagonal=1)
        for blk in self.blocks:
            x = blk(x, mask)
            if self.looped:
                for _ in range(2):  # 3 blocks used 3 times each
                    x = blk(x, mask)
        return self.head(self.ln(x))


def make_model(vocab_size, looped=False):
    if looped:
        return PicoModel(vocab_size, d=160, layers=3, heads=5, ff=432, looped=True)
    return PicoModel(vocab_size, d=128, layers=5, heads=4, ff=336)


@torch.no_grad()
def generate(model, vocab, request_text, device, max_new=160):
    model.eval()
    ids = [vocab.stoi[BOS]] + vocab.encode(request_text) + [vocab.stoi[SEP]]
    x = torch.tensor([ids], dtype=torch.long, device=device)
    out = []
    for _ in range(max_new):
        logits = model(x[:, -model.max_len:])
        nxt = int(logits[0, -1].argmax())
        if nxt == vocab.stoi[EOS]:
            break
        out.append(nxt)
        x = torch.cat([x, torch.tensor([[nxt]], device=device)], dim=1)
    return vocab.decode(out)


def build_batch(samples, vocab, device):
    """samples: list of (request_hidden, command_hidden). Returns input ids + label mask."""
    seqs, labels = [], []
    for req, cmd in samples:
        r = vocab.encode(req)
        c = vocab.encode(cmd) + [vocab.stoi[EOS]]
        seq = [vocab.stoi[BOS]] + r + [vocab.stoi[SEP]] + c
        lab = [-100]*(len(r) + 2) + c  # score only command tokens (SEP itself unscored)
        seqs.append(seq[:vocab_maxlen(vocab)]); labels.append(lab[:vocab_maxlen(vocab)])
    maxlen = max(len(s) for s in seqs)
    pad = vocab.stoi[PAD]
    x = torch.full((len(seqs), maxlen), pad, dtype=torch.long)
    y = torch.full((len(seqs), maxlen), -100, dtype=torch.long)
    for i, (s, l) in enumerate(zip(seqs, labels)):
        x[i, :len(s)] = torch.tensor(s)
        y[i, :len(l)] = torch.tensor(l)
    return x.to(device), y.to(device)


def vocab_maxlen(vocab):  # capped by PicoModel.max_len at call sites via config
    return 512
