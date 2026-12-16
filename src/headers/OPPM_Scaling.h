#ifndef OPPM_SCALING_H
#define OPPM_SCALING_H
#include "order_statistic_tree.h"
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <numeric>
#include <stdexcept>
#include <type_traits>
#include <utility>
#include <vector>

// Common positive INTEGER scale, with increase/flat/decrease transition cusps.
// T must have a consistent total order; floating-point inputs must be finite.
template <class T> class OPPMScaling {
public:
  struct Match {
    std::size_t start, end, scale;
    bool operator==(const Match &b) const {
      return start == b.start && end == b.end && scale == b.scale;
    }
  };

private:
  using I = std::size_t;
  static constexpr I none = static_cast<I>(-1);
  struct Runs {
    std::vector<I> pos, len;
    std::vector<T> cusp;
  };
  struct Table {
    std::vector<I> lo, hi;
  };
  using Ratio = std::pair<I, I>;
  std::vector<T> pattern_, center_, rotated_;
  Runs p_;
  Table center_table_, boundary_table_;
  std::vector<I> center_pi_, quotient_pi_;
  std::vector<Ratio> quotient_;
  static int cmp(const T &a, const T &b) {
    return (b < a) ? 1 : ((a < b) ? -1 : 0);
  }
  static void validate(const std::vector<T> &a) {
    if constexpr (std::is_floating_point_v<T>)
      for (const auto &x : a)
        if (!std::isfinite(x))
          throw std::invalid_argument("OPPMScaling requires finite values");
  }
  static Runs runs(const std::vector<T> &a) {
    Runs z;
    if (a.empty())
      return z;
    z.pos.push_back(0);
    z.cusp.push_back(a[0]);
    if (a.size() == 1)
      return z;
    int state = cmp(a[1], a[0]);
    for (I i = 2; i < a.size(); ++i) {
      int next = cmp(a[i], a[i - 1]);
      if (next != state) {
        z.pos.push_back(i - 1);
        z.cusp.push_back(a[i - 1]);
        state = next;
      }
    }
    z.pos.push_back(a.size() - 1);
    z.cusp.push_back(a.back());
    for (I i = 1; i < z.pos.size(); ++i)
      z.len.push_back(z.pos[i] - z.pos[i - 1]);
    return z;
  }
  static Table table(const std::vector<T> &a) {
    Table t;
    t.lo.assign(a.size(), none);
    t.hi.assign(a.size(), none);
    OrderStatisticTree<std::pair<T, I>> tree;
    for (I i = 0; i < a.size(); ++i) {
      I rank = tree.rank({a[i], 0});
      if (rank)
        t.lo[i] = tree.select(rank - 1)->second;
      if (rank < tree.size())
        t.hi[i] = tree.select(rank)->second;
      tree.insert({a[i], i});
    }
    return t;
  }
  // The already-matched prefix supplies all earlier order constraints.
  // Compare three-way relations, including equality, rather than <= alone.
  template <class Get>
  static bool extend(const std::vector<T> &a, const Table &t, I i, Get get) {
    if (t.lo[i] != none && cmp(a[t.lo[i]], a[i]) != cmp(get(t.lo[i]), get(i)))
      return false;
    if (t.hi[i] != none && cmp(a[t.hi[i]], a[i]) != cmp(get(t.hi[i]), get(i)))
      return false;
    return true;
  }
  static Ratio ratio(I a, I b) {
    I g = std::gcd(a, b);
    return {a / g, b / g};
  }
  template <class A> static std::vector<I> exact_pi(const A &a) {
    std::vector<I> pi(a.size());
    for (I i = 1, j = 0; i < a.size(); ++i) {
      while (j && a[i] != a[j])
        j = pi[j - 1];
      if (a[i] == a[j])
        ++j;
      pi[i] = j;
    }
    return pi;
  }
  template <class Emit>
  void enumerate(const std::vector<T> &text, Emit emit,
                 bool starts_only) const {
    validate(text);
    if (pattern_.empty() || text.empty())
      return;
    if (pattern_.size() == 1) {
      for (I s = 0; s < text.size(); ++s)
        emit(Match{s, s, 1});
      return;
    }
    if (text.size() < pattern_.size())
      return;
    Runs t = runs(text);
    I r = p_.len.size();
    if (r == 1) {
      int wanted = cmp(p_.cusp[1], p_.cusp[0]);
      for (I q = 0; q < t.len.size(); ++q) {
        if (cmp(t.cusp[q + 1], t.cusp[q]) != wanted || t.len[q] < p_.len[0])
          continue;
        for (I s = t.pos[q]; s <= t.pos[q + 1] - p_.len[0]; ++s) {
          I maxk = (t.pos[q + 1] - s) / p_.len[0];
          if (starts_only)
            maxk = 1;
          for (I k = 1; k <= maxk; ++k)
            emit(Match{s, s + k * p_.len[0], k});
        }
      }
      return;
    }
    // Mark exact middle quotient occurrences. r=2,3 have no quotient.
    std::vector<unsigned char> quotient_ok(t.cusp.size(), quotient_.empty());
    if (!quotient_.empty()) {
      for (I i = 0, j = 0; i + 1 < t.len.size(); ++i) {
        Ratio v = ratio(t.len[i], t.len[i + 1]);
        while (j && v != quotient_[j])
          j = quotient_pi_[j - 1];
        if (v == quotient_[j])
          ++j;
        if (j == quotient_.size()) {
          quotient_ok[i + 1 - j] = 1;
          j = quotient_pi_[j - 1];
        }
      }
    }
    auto candidate = [&](I j) {
      I last = j + center_.size() - 1;
      if (j == 0 || last + 1 >= t.cusp.size() || !quotient_ok[j])
        return;
      // Boundary run directions are essential with flat runs.
      if (cmp(p_.cusp[1], p_.cusp[0]) != cmp(t.cusp[j], t.cusp[j - 1]) ||
          cmp(p_.cusp[r], p_.cusp[r - 1]) !=
              cmp(t.cusp[last + 1], t.cusp[last]))
        return;
      I maxk = std::min(t.len[j - 1] / p_.len[0], t.len[last] / p_.len.back());
      if (!maxk)
        return;
      auto verify = [&](I k) {
        // Products fit: k is bounded by both available boundary runs.
        I s = t.pos[j] - k * p_.len[0], e = t.pos[last] + k * p_.len.back();
        auto get = [&](I i) -> const T & {
          if (i < center_.size())
            return t.cusp[j + i];
          return text[i == center_.size() ? e : s];
        };
        if (extend(rotated_, boundary_table_, center_.size(), get) &&
            extend(rotated_, boundary_table_, center_.size() + 1, get))
          emit(Match{s, e, k});
      };
      if (r == 2) {
        // No internal run fixes k. Total iterations across j are O(n).
        for (I k = 1; k <= maxk; ++k)
          verify(k);
      } else {
        if (t.len[j] % p_.len[1])
          return;
        I k = t.len[j] / p_.len[1];
        if (k && k <= maxk)
          verify(k);
      }
    };
    for (I i = 0, j = 0; i < t.cusp.size(); ++i) {
      auto matches = [&](I q) {
        return extend(center_, center_table_, q,
                      [&](I h) -> const T & { return t.cusp[i - q + h]; });
      };
      while (j && !matches(j))
        j = center_pi_[j - 1];
      if (matches(j))
        ++j;
      if (j == center_.size()) {
        candidate(i + 1 - j);
        j = center_pi_[j - 1];
      }
    }
  }

public:
  explicit OPPMScaling(const std::vector<T> &p) : pattern_(p) {
    validate(p);
    p_ = runs(p);
    if (p_.len.size() < 2)
      return;
    center_.assign(p_.cusp.begin() + 1, p_.cusp.end() - 1);
    center_table_ = table(center_);
    center_pi_.assign(center_.size(), 0);
    for (I i = 1, j = 0; i < center_.size(); ++i) {
      auto matches = [&](I q) {
        return extend(center_, center_table_, q,
                      [&](I h) -> const T & { return center_[i - q + h]; });
      };
      while (j && !matches(j))
        j = center_pi_[j - 1];
      if (matches(j))
        ++j;
      center_pi_[i] = j;
    }
    rotated_ = center_;
    rotated_.push_back(p_.cusp.back());
    rotated_.push_back(p_.cusp.front());
    boundary_table_ = table(rotated_);
    for (I i = 1; i + 2 < p_.len.size(); ++i)
      quotient_.push_back(ratio(p_.len[i], p_.len[i + 1]));
    quotient_pi_ = exact_pi(quotient_);
  }
  // Paper output: every distinct starting position, in ascending order.
  std::vector<I> search(const std::vector<T> &text) const {
    std::vector<unsigned char> seen(text.size());
    enumerate(text, [&](const Match &x) { seen[x.start] = 1; }, true);
    std::vector<I> result;
    for (I i = 0; i < seen.size(); ++i)
      if (seen[i])
        result.push_back(i);
    return result;
  }
  // Optional full output, in candidate traversal order. Singleton scale is 1 by
  // convention.
  std::vector<Match> searchMatches(const std::vector<T> &text) const {
    std::vector<Match> out;
    enumerate(text, [&](const Match &x) { out.push_back(x); }, false);
    return out;
  }
};
#endif
