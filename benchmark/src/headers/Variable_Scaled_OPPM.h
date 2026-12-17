#ifndef VARIABLE_SCALED_OPPM_H
#define VARIABLE_SCALED_OPPM_H

#include "order_statistic_tree.h"
#include "vsoppm_scale.h"
#include <limits>
#include <stdexcept>
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

template <typename T> class VariableScaledOPPM {
private:
  std::vector<T> pattern;
  VSOPPMScale max_scale_K{1, 1};
  VSOPPMScale min_scale_K{1, 1};

public:
  std::vector<size_t> pattern_cusp_indices; // Cusp들의 원본 인덱스
  std::vector<T> pattern_cusps;             // 모든 Cusp들의 배열 (크기: m'+1)
  std::vector<size_t> pattern_runs;         // 모든 Run들의 배열 (크기: m')

private:
  std::vector<int> cusp_pi; // 중심 Cusp (P_center_C) 실패 함수

  // OPPM-KMP를 위한 LMax, LMin (중심 극점 배열에 대해서만 계산됨)
  std::vector<int> pattern_LMax;
  std::vector<int> pattern_LMin;

  void preprocessPattern(const std::vector<T> &data) {
    if (data.size() < 2) return;

    int n = data.size();
    pattern_cusp_indices.push_back(0);
    pattern_cusps.push_back(data[0]);

    int current_state = -2; // -2: 초기상태, 1: 증가, 0: 유지(Flat), -1: 감소

    for (int i = 1; i < n; i++) {
        int next_state;
        if (data[i] > data[i - 1]) next_state = 1;
        else if (data[i] < data[i - 1]) next_state = -1;
        else next_state = 0;
        
        if (current_state == -2) {
            current_state = next_state;
        } else if (current_state != next_state) {
            // "증가<->감소" 뿐만 아니라 "증가/감소 <-> 평형(유지)" 상태 전환 시에도 전부 첨점 취급
            pattern_cusps.push_back(data[i - 1]);
            pattern_cusp_indices.push_back(i - 1);
            current_state = next_state;
        }
    }
    
    // 마지막 엘리먼트를 종단 첨점으로 추가
    pattern_cusps.push_back(data.back());
    pattern_cusp_indices.push_back(n - 1);

    // 인접 첨점 사이의 소요 시간(시간 배열 간격)을 Run으로 환산
    for (size_t i = 0; i < pattern_cusp_indices.size() - 1; ++i) {
        pattern_runs.push_back(pattern_cusp_indices[i + 1] - pattern_cusp_indices[i]);
    }
  }

  /**
   * 패턴 내부 중심부 중앙 첨점(P_center_C)에 대해 OS-Tree를 이용한 LMax, LMin
   * 연산
   */
  void computeCuspLMaxLMin() {
    size_t m_prime = pattern_runs.size();
    if (m_prime < 2)
      return;
    int len = m_prime - 1; // 중심 첨점 개수 (전체 m'+1 개 중 양 끝 제외)
    pattern_LMax.assign(len, -1);
    pattern_LMin.assign(len, -1);

    OrderStatisticTree<std::pair<T, int>> ost;

    for (int i = 0; i < len; i++) {
      std::pair<T, int> current_key = {pattern_cusps[1 + i], i};
      T current_val = current_key.first;

      size_t rank_for_lmax = ost.rank(current_key);
      if (rank_for_lmax > 0) {
        const auto *lmax_node = ost.select(rank_for_lmax - 1);
        if (lmax_node)
          pattern_LMax[i] = lmax_node->second; // second는 index
      }

      size_t rank_for_lmin = ost.rank({current_val, -1});
      if (rank_for_lmin < ost.size()) {
        // Find the smallest eligible value, then its rightmost previous index.
        // Every stored index is less than i, so (value, i) follows all ties.
        const T &value = ost.select(rank_for_lmin)->first;
        const size_t past_ties = ost.rank({value, i});
        pattern_LMin[i] = ost.select(past_ties - 1)->second;
      }

      ost.insert(current_key);
    }
  }

  /**
   * LMax, LMin을 이용해 텍스트와 패턴의 순위 동형을 KMP 중에 확인하는 함수
   */
  bool isOrderIsomorphicMatching(const std::vector<T> &text_array, int text_idx,
                                 int pattern_idx) {
    int lmax = pattern_LMax[pattern_idx];
    int lmin = pattern_LMin[pattern_idx];

    int window_start = text_idx - pattern_idx;

    T p_current = pattern_cusps[1 + pattern_idx];
    T t_current = text_array[text_idx];

    if (lmax != -1) {
      T p_lmax = pattern_cusps[1 + lmax];
      T t_lmax = text_array[window_start + lmax];

      if (p_lmax < p_current && !(t_lmax < t_current))
        return false;
      if (p_lmax == p_current && t_lmax != t_current)
        return false;
    }

    if (lmin != -1) {
      T p_lmin = pattern_cusps[1 + lmin];
      T t_lmin = text_array[window_start + lmin];

      if (p_current < p_lmin && !(t_current < t_lmin))
        return false;
      if (p_lmin == p_current && t_current != t_lmin)
        return false;
    }

    return true;
  }

  /**
   * 패턴 중심부 첨점(P_center_C)에 대한 실패함수(Pi) 계산
   */
  void computeCuspPi() {
    size_t m_prime = pattern_runs.size();
    if (m_prime < 2)
      return;
    int len = m_prime - 1;
    cusp_pi.assign(len, 0);
    int j = 0;
    for (int i = 1; i < len; i++) {
      while (j > 0 && !isOrderIsomorphicMatching(pattern_cusps, 1 + i, j)) {
        j = cusp_pi[j - 1];
      }
      if (isOrderIsomorphicMatching(pattern_cusps, 1 + i, j)) {
        j++;
        cusp_pi[i] = j;
      }
    }
  }

public:
  /**
   * 생성자
   * @param p : 검색하고자 하는 원본 패턴 배열
   * @param max_scale : 각 런에 허용할 최대 배율 한계 (K배)
   * @param min_scale : 각 런에 허용할 최소 배율 (기본값 1.0)
   */
  VariableScaledOPPM(const std::vector<T> &p, VSOPPMScale max_scale,
                     VSOPPMScale min_scale = VSOPPMScale(1, 1))
      : pattern(p), max_scale_K(max_scale), min_scale_K(min_scale) {
    if (max_scale_K < min_scale_K)
      throw std::invalid_argument("Minimum scale exceeds maximum scale");
    if (p.size() > static_cast<size_t>(std::numeric_limits<int>::max()/2))
      throw std::length_error("Pattern too large for int indices");
    preprocessPattern(pattern);
    computeCuspLMaxLMin();
    computeCuspPi();
  }

  VariableScaledOPPM(const std::vector<T> &p, double max_scale,
                     double min_scale = 1.0)
      : VariableScaledOPPM(p, VSOPPMScale::fromDouble(max_scale),
                           VSOPPMScale::fromDouble(min_scale)) {}

  /**
   * 가변 배율순위패턴매칭 메인 검색 함수
   * @param text : 검색 대상이 되는 전체 텍스트 배열
   * @return 매칭된 부분 문자열들의 {시작, 끝} 인덱스 페어 배열
   */
  struct SearchCounts {
    size_t windows=0, central=0, screened=0, ratio_tests=0, boundary=0;
  };
  std::vector<std::pair<size_t, size_t>> search(const std::vector<T> &text) {
    return searchImpl<false>(text, nullptr);
  }
  std::vector<std::pair<size_t, size_t>> searchCounted(const std::vector<T>& text, SearchCounts& counts) {
    counts = {};
    return searchImpl<true>(text, &counts);
  }
private:
  template<bool Count>
  std::vector<std::pair<size_t, size_t>> searchImpl(const std::vector<T>& text, SearchCounts* counts) {
    std::vector<std::pair<size_t, size_t>> result;
    if (pattern.empty() || text.empty()) return result;
    if (text.size() > static_cast<size_t>(std::numeric_limits<int>::max()/2))
      throw std::length_error("Text too large for int indices");
    // Singleton patterns have no runs: every one-character interval matches.
    if (pattern.size() == 1) {
      for (size_t i=0;i<text.size();++i) result.push_back({i,i});
      return result;
    }
    if (text.size() < 2) return result;
    // No central cusp: enumerate all monotone/constant substrings directly.
    // These cases have no central candidate j, so return all valid intervals.
    if (pattern_runs.size() == 1) {
      const int wanted = (pattern.back()>pattern.front())-(pattern.back()<pattern.front());
      for (size_t s=0;s+1<text.size();++s) {
        for (size_t e=s+1;e<text.size();++e) {
          const int direction=(text[e]>text[e-1])-(text[e]<text[e-1]);
          if(direction!=wanted) break;
          if(min_scale_K.permitsLower(e-s,pattern_runs[0]) &&
             max_scale_K.permitsUpper(e-s,pattern_runs[0])) result.push_back({s,e});
        }
      }
      return result;
    }

    VariableScaledOPPM<T> text_preprocessor;
    text_preprocessor.preprocessPattern(text);

    const auto &T_runs = text_preprocessor.pattern_runs;
    const auto &T_cusps = text_preprocessor.pattern_cusps;
    const auto &T_cusp_indices = text_preprocessor.pattern_cusp_indices;

    size_t m_prime = pattern_runs.size();
    if (m_prime < 2)
      return result; // 중심 첨점이 없는 너무 단순한 패턴은 생략

    // --- 사전에 p_0와 p_last의 중앙 첨점 대비 LMax, LMin을 계산 (O(m')) ---
    int p0_lmax_idx = -1, p0_lmin_idx = -1;
    int plast_lmax_idx = -1, plast_lmin_idx = -1;
    T p_0 = pattern_cusps[0];
    T p_last = pattern_cusps[m_prime];

    for (size_t c = 1; c < m_prime; c++) {
      T p_c = pattern_cusps[c];
      if (p_c <= p_0) {
        if (p0_lmax_idx == -1 || pattern_cusps[p0_lmax_idx] <= p_c)
          p0_lmax_idx = static_cast<int>(c);
      }
      if (p_c >= p_0) {
        if (p0_lmin_idx == -1 || pattern_cusps[p0_lmin_idx] >= p_c)
          p0_lmin_idx = static_cast<int>(c);
      }
      if (p_c <= p_last) {
        if (plast_lmax_idx == -1 || pattern_cusps[plast_lmax_idx] <= p_c)
          plast_lmax_idx = static_cast<int>(c);
      }
      if (p_c >= p_last) {
        if (plast_lmin_idx == -1 || pattern_cusps[plast_lmin_idx] >= p_c)
          plast_lmin_idx = static_cast<int>(c);
      }
    }

    // 1. Primary Candidate Search (Cusp Matching)
    int len_c = m_prime - 1;
    int j_oppm = 0;
    std::vector<int> candidates;

    for (size_t i = 0; i < T_cusps.size(); i++) {
      while (j_oppm > 0 && !isOrderIsomorphicMatching(T_cusps, i, j_oppm)) {
        j_oppm = cusp_pi[j_oppm - 1];
      }
      if (isOrderIsomorphicMatching(T_cusps, i, j_oppm)) {
        j_oppm++;
      }
      if (j_oppm == len_c) {
        int j = static_cast<int>(i) - len_c + 1;
        candidates.push_back(j);
        j_oppm = cusp_pi[j_oppm - 1];
      }
    }

    // 2 & 3. Secondary Candidate Search (Run Length) & Boundary Verification
    if constexpr (Count) {
      counts->central = candidates.size();
      counts->windows = T_cusps.size() < static_cast<size_t>(len_c) ? 0 : T_cusps.size()-len_c+1;
    }
    for (int j : candidates) {
      // Positive boundary lengths require one neighboring run on each side.
      const size_t last_center = static_cast<size_t>(j) + len_c - 1;
      if (j <= 0 || last_center + 1 >= T_cusps.size()) continue;
      auto direction = [](const T &a, const T &b) { return (b>a)-(b<a); };
      if (direction(pattern_cusps[0],pattern_cusps[1]) !=
          direction(T_cusps[j-1],T_cusps[j])) continue;
      if (direction(pattern_cusps[m_prime-1],pattern_cusps[m_prime]) !=
          direction(T_cusps[last_center],T_cusps[last_center+1])) continue;
      // Exact rational internal run checks.
      if constexpr (Count) ++counts->screened;
      bool valid_runs = true;
      for (int i = 0; i < len_c - 1; i++) {
        size_t p_run = pattern_runs[1 + i];
        size_t t_run = T_runs[j + i];
        if constexpr (Count) ++counts->ratio_tests;
        // 최소 배수 이상, 최대 K 배수 이하
        if (!min_scale_K.permitsLower(t_run,p_run) || !max_scale_K.permitsUpper(t_run,p_run)) {
          valid_runs = false;
          break;
        }
      }
      if (!valid_runs)
        continue;
      if constexpr (Count) ++counts->boundary;

      int first_cusp_idx = static_cast<int>(T_cusp_indices[j]);
      int last_cusp_idx = static_cast<int>(T_cusp_indices[j + m_prime - 2]);

      // [양 끝 경계 범위 산정]
      size_t p_run_start = pattern_runs[0];
      const auto start_min = min_scale_K.ceilProduct(p_run_start);
      if (start_min > static_cast<size_t>(first_cusp_idx)) continue;
      int p_start_min_dist = static_cast<int>(start_min);
      int p_start_max_dist = static_cast<int>(std::min<std::uint64_t>(
          text.size(), max_scale_K.floorProduct(p_run_start)));

      int max_s = first_cusp_idx - p_start_min_dist;
      if (max_s < 0)
        continue;
      int min_s = std::max(0, first_cusp_idx - p_start_max_dist);

      // s must be at or after the preceding cusp.
      int boundary_min_s =
          (j > 0) ? static_cast<int>(T_cusp_indices[j - 1]) : 0;
      min_s = std::max(min_s, boundary_min_s);

      size_t p_run_end = pattern_runs[m_prime - 1];
      const auto end_min = min_scale_K.ceilProduct(p_run_end);
      if (end_min > text.size()-1-static_cast<size_t>(last_cusp_idx)) continue;
      int p_end_min_dist = static_cast<int>(end_min);
      int p_end_max_dist = static_cast<int>(std::min<std::uint64_t>(
          text.size(), max_scale_K.floorProduct(p_run_end)));

      int min_e = last_cusp_idx + p_end_min_dist;
      if (min_e >= static_cast<int>(text.size()))
        continue;
      int max_e = std::min(static_cast<int>(text.size() - 1),
                           last_cusp_idx + p_end_max_dist);

      int boundary_max_e =
          (j + m_prime - 2 + 1 < T_cusp_indices.size())
              ? static_cast<int>(T_cusp_indices[j + m_prime - 2 + 1])
              : static_cast<int>(text.size() - 1);
      max_e = std::min(max_e, boundary_max_e);

      // Step 1: LMax/LMin direction evaluation: O(1) per call.
      // 반환값: 0(정답 범위), -1(index 증가 필요=오른쪽으로), 1(index 감소
      // 필요=왼쪽으로)
      auto get_eval_s = [&](int s) -> int {
        T t_s = text[s];
        bool increasing =
            (pattern_cusps[0] < pattern_cusps[1]); // 시작 런의 단조성

        if (p0_lmax_idx != -1) {
          T t_c = text[T_cusp_indices[j + p0_lmax_idx - 1]];
          T p_c = pattern_cusps[p0_lmax_idx];
          if (p_0 > p_c && !(t_s > t_c))
            return increasing ? -1 : 1;
          if (p_0 == p_c && t_s < t_c)
            return increasing ? -1 : 1;
          if (p_0 == p_c && t_s > t_c)
            return increasing ? 1 : -1;
        }
        if (p0_lmin_idx != -1) {
          T t_c = text[T_cusp_indices[j + p0_lmin_idx - 1]];
          T p_c = pattern_cusps[p0_lmin_idx];
          if (p_0 < p_c && !(t_s < t_c))
            return increasing ? 1 : -1;
          if (p_0 == p_c && t_s > t_c)
            return increasing ? 1 : -1;
          if (p_0 == p_c && t_s < t_c)
            return increasing ? -1 : 1;
        }
        return 0;
      };

      auto get_eval_e = [&](int e) -> int {
        T t_e = text[e];
        bool increasing = (pattern_cusps[m_prime - 1] <
                           pattern_cusps[m_prime]); // 끝 런의 단조성

        if (plast_lmax_idx != -1) {
          T t_c = text[T_cusp_indices[j + plast_lmax_idx - 1]];
          T p_c = pattern_cusps[plast_lmax_idx];
          if (p_last > p_c && !(t_e > t_c))
            return increasing ? -1 : 1;
          if (p_last == p_c && t_e < t_c)
            return increasing ? -1 : 1;
          if (p_last == p_c && t_e > t_c)
            return increasing ? 1 : -1;
        }
        if (plast_lmin_idx != -1) {
          T t_c = text[T_cusp_indices[j + plast_lmin_idx - 1]];
          T p_c = pattern_cusps[plast_lmin_idx];
          if (p_last < p_c && !(t_e < t_c))
            return increasing ? 1 : -1;
          if (p_last == p_c && t_e > t_c)
            return increasing ? 1 : -1;
          if (p_last == p_c && t_e < t_c)
            return increasing ? -1 : 1;
        }
        return 0;
      };

      // 범용 이진 탐색 함수 (Lower & Upper Bound 획득)
      auto find_range = [&](int min_idx, int max_idx,
                            auto eval_func) -> std::pair<int, int> {
        int first_valid = -1, last_valid = -1;
        if (min_idx > max_idx) return {-1,-1};
        // A constant run is either entirely valid or entirely invalid.
        if (text[min_idx] == text[max_idx]) {
          if (eval_func(min_idx)==0) return {min_idx,max_idx};
          return {-1,-1};
        }

        // Lower bound 느낌의 첫 번째 유효 인덱스 찾기
        int l = min_idx, r = max_idx;
        while (l <= r) {
          int mid = l + (r - l) / 2;
          int cmp = eval_func(mid);
          if (cmp == 0) {
            first_valid = mid;
            r = mid - 1; // 더 앞쪽에도 유효한 값이 있는지 탐색
          } else if (cmp < 0) {
            l = mid + 1; // 너무 값이 작음(또는 큼) -> 탐색 범위를 오른쪽으로
          } else {
            r = mid - 1; // 탐색 범위를 왼쪽으로
          }
        }
        if (first_valid == -1)
          return {-1, -1};

        // Upper bound 느낌의 마지막 유효 인덱스 찾기
        last_valid = first_valid;
        l = first_valid;
        r = max_idx;
        while (l <= r) {
          int mid = l + (r - l) / 2;
          int cmp = eval_func(mid);
          if (cmp == 0) {
            last_valid = mid;
            l = mid + 1; // 더 뒤쪽에도 유효한 값이 있는지 탐색
          } else if (cmp < 0) {
            l = mid + 1;
          } else {
            r = mid - 1;
          }
        }
        return {first_valid, last_valid};
      };

      // Step 2 & 3: O(log(W+2)) binary search per boundary window.
      auto s_range = find_range(min_s, max_s, get_eval_s);
      int s_min_idx = s_range.first;
      int s_max_idx = s_range.second;
      if (s_min_idx == -1)
        continue;

      auto e_range = find_range(min_e, max_e, get_eval_e);
      int e_min_idx = e_range.first;
      int e_max_idx = e_range.second;
      if (e_min_idx == -1)
        continue;

      // Step 4: 경계 쌍(Boundary Pairs) 교차 검증
      bool found_pair = false;
      T p_0 = pattern_cusps[0];
      T p_last = pattern_cusps[m_prime];
      
      std::array<std::pair<int, int>, 4> corners{{
          {s_min_idx, e_min_idx}, {s_min_idx, e_max_idx},
          {s_max_idx, e_min_idx}, {s_max_idx, e_max_idx}}};
      std::sort(corners.begin(), corners.end(), [](const auto &a, const auto &b) {
        const int span_a = a.second - a.first;
        const int span_b = b.second - b.first;
        return span_a != span_b ? span_a > span_b : a.first < b.first;
      });
      for (const auto &[s, e] : corners) {
        T t_s = text[s];
        T t_e = text[e];

        bool pair_ok = true;
        if (p_0 < p_last && !(t_s < t_e))
          pair_ok = false;
        if (p_0 > p_last && !(t_s > t_e))
          pair_ok = false;
        if (p_0 == p_last && !(t_s == t_e))
          pair_ok = false;

        if (pair_ok) {
          result.push_back({static_cast<size_t>(s), static_cast<size_t>(e)});
          found_pair = true;
          break;
        }
      }

      // 2. 투 포인터 공통값 탐색 (p_0 == p_last일 때, 끝점에서 못 찾은 경우)
      // 전체 탐색에서 텍스트의 각 런(Run)은 S와 E로 최대 1번씩만 사용되므로 O(n)으로 분할 상환됨.
      if (!found_pair && p_0 == p_last) {
        int s_start = s_min_idx, s_end = s_max_idx, s_step = 1;
        if (text[s_min_idx] > text[s_max_idx]) {
          s_start = s_max_idx;
          s_end = s_min_idx;
          s_step = -1;
        }

        int e_start = e_min_idx, e_end = e_max_idx, e_step = 1;
        if (text[e_min_idx] > text[e_max_idx]) {
          e_start = e_max_idx;
          e_end = e_min_idx;
          e_step = -1;
        }

        int cur_s = s_start;
        int cur_e = e_start;

        while (true) {
          T t_s = text[cur_s];
          T t_e = text[cur_e];

          if (t_s == t_e) {
            result.push_back({static_cast<size_t>(cur_s), static_cast<size_t>(cur_e)});
            found_pair = true;
            break;
          }

          if (t_s < t_e) {
            if (cur_s == s_end) break;
            cur_s += s_step;
          } else {
            if (cur_e == e_end) break;
            cur_e += e_step;
          }
        }
      }
    }

    return result;
  }

public:
  VariableScaledOPPM() {}
};

#endif // VARIABLE_SCALED_OPPM_H
