//! A short list kept on the stack. The field holds at most four Pokemon and a bench at most five, and the search asks
//! who they are millions of times.

const ROOM: usize = 6;

#[derive(Clone, Copy, Default)]
pub struct Few<T> {
    items: [T; ROOM],
    len: usize,
}

impl<T: Copy + Default> Few<T> {
    pub fn new() -> Self {
        Few { items: [T::default(); ROOM], len: 0 }
    }
    pub fn push(&mut self, item: T) {
        // A side has at most six Pokemon, so this holds every list the engine makes.
        assert!(self.len < ROOM, "a short list holds at most {ROOM}");
        self.items[self.len] = item;
        self.len += 1;
    }
}

impl<T> std::ops::Deref for Few<T> {
    type Target = [T];
    fn deref(&self) -> &[T] {
        &self.items[..self.len]
    }
}

impl<T> std::ops::DerefMut for Few<T> {
    fn deref_mut(&mut self) -> &mut [T] {
        &mut self.items[..self.len]
    }
}

impl<T: Copy + Default> FromIterator<T> for Few<T> {
    fn from_iter<I: IntoIterator<Item = T>>(items: I) -> Self {
        let mut out = Few::new();
        items.into_iter().for_each(|item| out.push(item));
        out
    }
}

impl<T: Copy> IntoIterator for Few<T> {
    type Item = T;
    type IntoIter = std::iter::Take<std::array::IntoIter<T, ROOM>>;
    fn into_iter(self) -> Self::IntoIter {
        self.items.into_iter().take(self.len)
    }
}

impl<'a, T> IntoIterator for &'a Few<T> {
    type Item = &'a T;
    type IntoIter = std::slice::Iter<'a, T>;
    fn into_iter(self) -> Self::IntoIter {
        self.items[..self.len].iter()
    }
}
