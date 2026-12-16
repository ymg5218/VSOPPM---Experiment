#include "headers/chhabra_tarhio2016.h"
#include "headers/OPPM_Scaling.h"
#include "headers/Variable_Scaled_OPPM.h"
#include <iostream>
#include <vector>
#include <stdexcept>

using Seq = std::vector<int>;
using VS = VariableScaledOPPM<int>;
using Hits = std::vector<std::pair<size_t,size_t>>;

Seq read_sequence() {
    size_t n;
    if (!(std::cin >> n) || n == 0) throw std::runtime_error("missing sequence");
    Seq seq(n);
    for (int &x: seq)
        if (!(std::cin >> x) || x < 0 || x > 127) throw std::runtime_error("invalid pitch");
    return seq;
}

void report(const std::string &method, const Hits &hits, VS::SearchCounts c = {}) {
    std::cout << method << ' ' << c.windows << ' ' << c.central << ' '
              << c.screened << ' ' << c.ratio_tests << ' ' << c.boundary;
    for (auto [s,e]: hits) std::cout << ' ' << s << ':' << e;
    std::cout << '\n';
}

int main() try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    size_t count;
    if (!(std::cin >> count)) return 1;
    const auto p = read_sequence();
    traditional_oppm::ChhabraTarhio2016<int> traditional(p);
    OPPMScaling<int> scaled(p);
    for (size_t i=0; i<count; ++i) {
        const auto t = read_sequence();
        report("Traditional_OPPM", traditional.search(t));
        Hits hits;
        for (auto m: scaled.searchMatches(t)) hits.emplace_back(m.start,m.end);
        report("Scaled_OPPM", hits);
        // Append the new lower bound to preserve the previous output order.
        static constexpr const char* lower_labels[] = {"0.25", "0.5", "0.75", "1"};
        for (int lower: {2,3,4,1}) for (int upper: {1,2,3,5}) {
            VS matcher(p, VSOPPMScale(upper,1), VSOPPMScale(lower,4));
            VS::SearchCounts c{};
            auto matches = matcher.searchCounted(t,c);
            std::string label = lower_labels[lower-1];
            report("VSOPPM["+label+","+std::to_string(upper)+"]",matches,c);
        }
    }
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
