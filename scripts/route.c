/* Find the way of a bus through the streets of its itinerary, in order.
   State = (directed edge, number of items reached). Driving on a street that is not the current item costs more,
   leaving out an item costs SKIP, turning round costs UTURN. See build_lines.py. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define UTURN 500
typedef struct { float c; int s; } H;
static H *h; static long hn, hc;
static void push(float c, int s) { if (hn == hc) h = realloc(h, sizeof(H) * (hc = hc ? hc * 2 : 1 << 20)); long i = hn++;
  while (i && h[(i - 1) / 2].c > c) { h[i] = h[(i - 1) / 2]; i = (i - 1) / 2; } h[i].c = c; h[i].s = s; }
static H pop(void) { H t = h[0], x = h[--hn]; long i = 0, k; while ((k = 2 * i + 1) < hn) { if (k + 1 < hn && h[k + 1].c < h[k].c) k++;
  if (h[k].c >= x.c) break; h[i] = h[k]; i = k; } h[i] = x; return t; }
/* stdin (binary): E, N, L; from[E], to[E], cost[E] (float); on[L][E] bytes: edge is on item; at[L][N] floats: cost to touch a place (<0 = no);
   kind[L] (0 street, 1 place), skip[L] (float); start node, end node, off-list factor (float) */
#define RD(p, n) if (fread(p, sizeof *(p), n, stdin) != (size_t)(n)) return 1
int main(void) { int E, N, L; RD(&E, 1); RD(&N, 1); RD(&L, 1);
  int *a = malloc(4L * E), *b = malloc(4L * E), *kind = malloc(4L * L); float *c = malloc(4L * E), *skip = malloc(4L * L), off; int s0, s1;
  unsigned char *on = malloc((long)L * E); float *at = malloc(4L * L * N);
  RD(a, E); RD(b, E); RD(c, E); RD(on, (long)L * E); RD(at, (long)L * N); RD(kind, L); RD(skip, L); RD(&s0, 1); RD(&s1, 1); RD(&off, 1);
  int *first = calloc(N + 2, 4), *ed = malloc(4L * E); for (int e = 0; e < E; e++) first[a[e] + 2]++; for (int i = 2; i <= N + 1; i++) first[i] += first[i - 1];
  for (int e = 0; e < E; e++) ed[first[a[e] + 1]++] = e;
  long S = (long)E * (L + 1); float *d = malloc(4 * S); int *p = malloc(4 * S); for (long i = 0; i < S; i++) d[i] = 1e30f, p[i] = -2;
#define GO(e, k, v, from) do { long z = (long)(e) * (L + 1) + (k); float y = (v); if (y < d[z]) { d[z] = y; p[z] = (from); push(y, (int)z); } } while (0)
  for (int i = first[s0]; i < first[s0 + 1]; i++) { int e = ed[i]; GO(e, 0, c[e], -1); if (L && !kind[0] && on[e]) GO(e, 1, c[e], -1); }
  long end = -1;
  while (hn) { H t = pop(); long q = t.s; if (t.c > d[q]) continue; int e = q / (L + 1), k = q % (L + 1), v = b[e];
    if (k == L && v == s1) { end = q; break; }
    if (k < L) { if (kind[k]) { float w = at[(long)k * N + v]; if (w >= 0) GO(e, k + 1, t.c + w, (int)q); } if (skip[k] >= 0) GO(e, k + 1, t.c + skip[k], (int)q); }
    for (int i = first[v]; i < first[v + 1]; i++) { int f = ed[i]; float u = b[f] == a[e] ? UTURN : 0; int cur = k && !kind[k - 1] && on[(long)(k - 1) * E + f];
      GO(f, k, t.c + u + c[f] * (cur ? 1 : off), (int)q); if (k < L && !kind[k] && on[(long)k * E + f]) GO(f, k + 1, t.c + u + c[f], (int)q); } }
  if (end < 0) return 2; long n = 0; for (long q = end; q >= 0; q = p[q]) n++; int *o = malloc(4 * n); long i = n; for (long q = end; q >= 0; q = p[q]) o[--i] = (int)q;
  for (i = 0; i < n; i++) printf("%ld %ld\n", (long)o[i] / (L + 1), (long)o[i] % (L + 1)); return 0; }
