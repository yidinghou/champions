//! CPython's `random.Random` (MT19937), draw for draw, and the float sum Python 3.12 uses.

const N: usize = 624;
const M: usize = 397;

#[derive(Clone)]
pub struct Random {
    mt: [u32; N],
    index: usize,
}

impl Random {
    /// `random.Random(seed)` for a non-negative integer seed.
    pub fn new(seed: u64) -> Random {
        let mut key = vec![seed as u32];
        if seed >> 32 != 0 {
            key.push((seed >> 32) as u32);
        }
        let mut r = Random { mt: [0; N], index: N };
        r.init_by_array(&key);
        r
    }

    /// Continue from `random.getstate()`'s 624 words and index.
    #[allow(dead_code)] // the search (spec 009) restores a battle's generator
    pub fn from_state(words: &[u64]) -> Option<Random> {
        if words.len() != N + 1 || words[N] as usize > N {
            return None;
        }
        let mut mt = [0u32; N];
        for (i, w) in words[..N].iter().enumerate() {
            mt[i] = u32::try_from(*w).ok()?;
        }
        Some(Random { mt, index: words[N] as usize })
    }

    fn init_genrand(&mut self, s: u32) {
        self.mt[0] = s;
        for i in 1..N {
            let prev = self.mt[i - 1];
            self.mt[i] = 1812433253u32.wrapping_mul(prev ^ (prev >> 30)).wrapping_add(i as u32);
        }
        self.index = N;
    }

    fn init_by_array(&mut self, key: &[u32]) {
        self.init_genrand(19650218);
        let (mut i, mut j) = (1usize, 0usize);
        for _ in 0..N.max(key.len()) {
            let prev = self.mt[i - 1];
            self.mt[i] = (self.mt[i] ^ (prev ^ (prev >> 30)).wrapping_mul(1664525))
                .wrapping_add(key[j])
                .wrapping_add(j as u32);
            i += 1;
            j += 1;
            if i >= N {
                self.mt[0] = self.mt[N - 1];
                i = 1;
            }
            if j >= key.len() {
                j = 0;
            }
        }
        for _ in 0..N - 1 {
            let prev = self.mt[i - 1];
            self.mt[i] = (self.mt[i] ^ (prev ^ (prev >> 30)).wrapping_mul(1566083941)).wrapping_sub(i as u32);
            i += 1;
            if i >= N {
                self.mt[0] = self.mt[N - 1];
                i = 1;
            }
        }
        self.mt[0] = 0x8000_0000;
    }

    pub fn next_u32(&mut self) -> u32 {
        if self.index >= N {
            for k in 0..N {
                let y = (self.mt[k] & 0x8000_0000) | (self.mt[(k + 1) % N] & 0x7fff_ffff);
                self.mt[k] = self.mt[(k + M) % N] ^ (y >> 1) ^ if y & 1 != 0 { 0x9908_b0df } else { 0 };
            }
            self.index = 0;
        }
        let mut y = self.mt[self.index];
        self.index += 1;
        y ^= y >> 11;
        y ^= (y << 7) & 0x9d2c_5680;
        y ^= (y << 15) & 0xefc6_0000;
        y ^ (y >> 18)
    }

    /// `random()`: a float in [0, 1) with 53 bits.
    pub fn random(&mut self) -> f64 {
        let a = (self.next_u32() >> 5) as f64;
        let b = (self.next_u32() >> 6) as f64;
        (a * 67108864.0 + b) * (1.0 / 9007199254740992.0)
    }

    /// `getrandbits(k)` for k up to 32.
    pub fn getrandbits(&mut self, k: u32) -> u32 {
        if k == 0 {
            0
        } else {
            self.next_u32() >> (32 - k)
        }
    }

    /// An int in [0, n), by rejection sampling as `Random._randbelow` does. n > 0 and below 2^32.
    pub fn below(&mut self, n: u32) -> u32 {
        let k = 32 - n.leading_zeros();
        loop {
            let r = self.getrandbits(k);
            if r < n {
                return r;
            }
        }
    }

    /// `randint(a, b)`, both ends included.
    pub fn randint(&mut self, a: i64, b: i64) -> i64 {
        a + self.below((b - a + 1) as u32) as i64
    }

    /// `choice(seq)`'s index.
    pub fn choice_index(&mut self, len: usize) -> usize {
        self.below(len as u32) as usize
    }
}

/// `sum()` of floats as Python 3.12 and later compute it (Neumaier's compensated summation).
#[allow(dead_code)] // the search (spec 009) averages results as Python does
pub fn float_sum<I: IntoIterator<Item = f64>>(items: I) -> f64 {
    let (mut total, mut lost) = (0.0f64, 0.0f64);
    for x in items {
        let t = total + x;
        if total.abs() >= x.abs() {
            lost += (total - t) + x;
        } else {
            lost += (x - t) + total;
        }
        total = t;
    }
    if lost != 0.0 && lost.is_finite() {
        total += lost;
    }
    total
}

#[cfg(test)]
mod tests {
    use super::*;

    // Every expected value below was read from Python 3.12+'s `random` and `sum`.
    #[test]
    fn matches_cpython_for_several_seeds() {
        type Row = (u64, [f64; 3], [u32; 3], [i64; 5], [i64; 2]);
        let rows: [Row; 5] = [
            (0, [0.8444218515250481, 0.7579544029403025, 0.420571580830845], [1112038970, 30, 1], [100, 97, 94, 100, 96], [0, 65]),
            (1, [0.13436424411240122, 0.8474337369372327, 0.763774618976614], [1095513148, 3, 0], [99, 100, 97, 91, 88], [0, 4]),
            (42, [0.6394267984578837, 0.025010755222666936, 0.27502931836911926], [958682846, 4, 1], [88, 87, 98, 86, 85], [0, 28]),
            (8589934599, [0.7042964166818435, 0.15008850079098557, 0.3008874427351991], [2397432381, 15, 0], [93, 88, 95, 85, 86], [0, 65]),
            (123456789012345, [0.6744750084019356, 0.2923275784421222, 0.22484093741322975], [2254124959, 28, 0], [91, 99, 89, 93, 94], [0, 63]),
        ];
        for (seed, floats, bits, ints, last) in rows {
            let mut r = Random::new(seed);
            assert_eq!([r.random(), r.random(), r.random()], floats, "random() for {seed}");
            assert_eq!([r.getrandbits(32), r.getrandbits(5), r.getrandbits(1)], bits, "getrandbits for {seed}");
            let got: Vec<i64> = (0..5).map(|_| r.randint(85, 100)).collect();
            assert_eq!(got, ints, "randint for {seed}");
            assert_eq!([r.randint(0, 0), r.randint(1, 100)], last, "randint(0,0) for {seed}");
        }
    }

    #[test]
    fn continues_from_a_saved_state() {
        let mut r = Random::new(7);
        for _ in 0..700 {
            r.random();
        }
        let mut words: Vec<u64> = r.mt.iter().map(|w| *w as u64).collect();
        words.push(r.index as u64);
        assert_eq!(r.index, 152);
        let mut restored = Random::from_state(&words).unwrap();
        assert_eq!(restored.random(), 0.33805157034346633);
        assert_eq!(restored.randint(1, 1000), 431);
    }

    #[test]
    fn sums_floats_as_python_does() {
        assert_eq!(float_sum([0.1; 10]), 1.0);
        assert_ne!([0.1f64; 10].iter().fold(0.0, |a, b| a + b), 1.0);
        assert_eq!(float_sum([1.0, 1e100, 1.0, -1e100]), 2.0);
        assert_eq!(float_sum([0.1, 0.2, 0.3]), 0.6);
    }
}
