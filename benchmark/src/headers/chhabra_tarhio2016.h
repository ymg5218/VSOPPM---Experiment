#ifndef TRADITIONAL_OPPM_CHHABRA_TARHIO2016_H
#define TRADITIONAL_OPPM_CHHABRA_TARHIO2016_H

#include <algorithm>
#include <cstddef>
#include <numeric>
#include <stdexcept>
#include <type_traits>
#include <utility>
#include <vector>

namespace traditional_oppm {

// Sections 3 and 5: binary filtration + sorted-position verification,
// using the paper's KMP filter variant (KOPM).
template <typename T>
class ChhabraTarhio2016 {
    static_assert(std::is_integral_v<T>, "Integer input is required");
    using Index = std::size_t;
    Index length_;
    std::vector<Index> order_, failure_;
    std::vector<bool> equal_, binary_;

    bool verify(const std::vector<T>& text, Index start) const {
        for (Index i = 0; i + 1 < length_; ++i) {
            const T a = text[start + order_[i]];
            const T b = text[start + order_[i + 1]];
            if (equal_[i] ? a != b : !(a < b)) return false;
        }
        return true;
    }

public:
    explicit ChhabraTarhio2016(const std::vector<T>& pattern)
        : length_(pattern.size()), order_(pattern.size()) {
        if (pattern.empty()) throw std::invalid_argument("Pattern must be nonempty");
        std::iota(order_.begin(), order_.end(), 0);
        std::stable_sort(order_.begin(), order_.end(), [&](Index a, Index b) {
            return pattern[a] < pattern[b];
        });
        for (Index i = 0; i + 1 < length_; ++i) {
            equal_.push_back(pattern[order_[i]] == pattern[order_[i + 1]]);
            binary_.push_back(pattern[i] < pattern[i + 1]);
        }
        failure_.assign(binary_.size(), 0);
        Index matched = 0;
        for (Index i = 1; i < binary_.size(); ++i) {
            while (matched && binary_[i] != binary_[matched]) {
                matched = failure_[matched - 1];
            }
            if (binary_[i] == binary_[matched]) ++matched;
            failure_[i] = matched;
        }
    }

    std::vector<std::pair<Index, Index>> search(const std::vector<T>& text) const {
        std::vector<std::pair<Index, Index>> results;
        if (text.size() < length_) return results;
        if (length_ == 1) {
            for (Index i = 0; i < text.size(); ++i) results.emplace_back(i, i);
            return results;
        }
        Index matched = 0;
        for (Index i = 0; i + 1 < text.size(); ++i) {
            const bool bit = text[i] < text[i + 1]; // Online encoding.
            while (matched && bit != binary_[matched]) matched = failure_[matched - 1];
            if (bit == binary_[matched]) ++matched;
            if (matched == binary_.size()) {
                const Index start = i + 1 - matched;
                if (verify(text, start)) results.emplace_back(start, i + 1);
                matched = failure_[matched - 1];
            }
        }
        return results;
    }
};
} // namespace traditional_oppm
#endif
