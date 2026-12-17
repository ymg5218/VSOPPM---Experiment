#include "headers/chhabra_tarhio2016.h"
#include "headers/OPPM_Scaling.h"
#include "headers/Variable_Scaled_OPPM.h"
#include <chrono>
#include <fstream>
#include <iostream>
#include <limits>

using Seq=std::vector<int>;
using Clock=std::chrono::steady_clock;
long long integer(std::istream& f) {
    long long x; if (!(f>>x)) throw std::runtime_error("Invalid/truncated integer input"); return x;
}
int value(std::istream& f) {
    auto x=integer(f);
    if(x<std::numeric_limits<int>::min() || x>std::numeric_limits<int>::max())
        throw std::runtime_error("Input exceeds int range");
    return static_cast<int>(x);
}
void end(std::istream& f) { f>>std::ws; if(!f.eof()) throw std::runtime_error("Unexpected extra input"); }
struct Sample {long long prep,search; std::size_t count;};
template<class Build,class Search> Sample measure(Build build,Search search) {
    auto a=Clock::now(); auto matcher=build(); auto b=Clock::now();
    auto result=search(matcher); auto c=Clock::now();
    return {std::chrono::duration_cast<std::chrono::nanoseconds>(b-a).count(),
            std::chrono::duration_cast<std::chrono::nanoseconds>(c-b).count(),result.size()};
}
int main(int argc,char** argv) try {
    if(argc!=8) throw std::runtime_error("text patterns random repeats warmup limit output");
    std::ifstream tf(argv[1]),pf(argv[2]);
    if(!tf || !pf) throw std::runtime_error("Cannot open input");
    bool random=std::stoi(argv[3])!=0;
    long long alphabet=0; if(random) alphabet=integer(tf);
    auto n=integer(tf); if(n<1) throw std::runtime_error("Invalid text length");
    Seq t(static_cast<std::size_t>(n)); for(auto& x:t) x=value(tf); end(tf);
    if(random && integer(pf)!=alphabet) throw std::runtime_error("Alphabet mismatch");
    auto m=integer(pf),q=integer(pf); if(m<1 || q<1) throw std::runtime_error("Invalid patterns header");
    std::vector<Seq> patterns(static_cast<std::size_t>(q),Seq(static_cast<std::size_t>(m)));
    for(auto& p:patterns) for(auto& x:p) x=value(pf); end(pf);
    int repeats=std::stoi(argv[4]),warm=std::stoi(argv[5]),limit=std::stoi(argv[6]);
    if(repeats<1 || warm<0 || limit<0) throw std::runtime_error("Invalid execution settings");
    const VSOPPMScale lower[]={ {1,1},{1,1},{1,2},{1,2} };
    const VSOPPMScale upper[]={ {1,1},{2,1},{2,1},{3,1} };
    std::ofstream out(argv[7]); if(!out) throw std::runtime_error("Cannot open output");
    out<<"pattern_id,repeat,slot,method,pattern_length,text_length,occurrences,preprocess_ns,search_ns,total_ns\n";
    auto count=limit ? std::min<std::size_t>(patterns.size(),limit):patterns.size();
    for(std::size_t id=0;id<count;++id) {
        const auto& p=patterns[id]; std::size_t expected[6]{}; bool seen[6]{};
        for(int round=-warm;round<repeats;++round) for(int slot=0;slot<6;++slot) {
            int method=(id+round+warm+slot)%6;
            auto s=method==0 ? measure([&]{return traditional_oppm::ChhabraTarhio2016<int>(p);},[&](auto& a){return a.search(t);})
                :method==1 ? measure([&]{return OPPMScaling<int>(p);},[&](auto& a){return a.searchMatches(t);})
                :measure([&]{return VariableScaledOPPM<int>(p,upper[method-2],lower[method-2]);},[&](auto& a){return a.search(t);});
            if(seen[method] && expected[method]!=s.count) throw std::runtime_error("Unstable occurrence count");
            seen[method]=true; expected[method]=s.count;
            if(round>=0) out<<id+1<<','<<round+1<<','<<slot+1<<','<<method<<','<<m<<','<<n<<','<<s.count<<','<<s.prep<<','<<s.search<<','<<s.prep+s.search<<'\n';
        }
        out.flush();
    }
} catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
