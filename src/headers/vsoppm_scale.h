#ifndef VSOPPM_SCALE_H
#define VSOPPM_SCALE_H

#include <charconv>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>

// Exact positive rational scale. Arithmetic overflow is reported, never rounded.
class VSOPPMScale {
  std::uint64_t num_, den_;
  static std::uint64_t gcd(std::uint64_t a, std::uint64_t b) noexcept {
    while (b != 0) {
      std::uint64_t r = a % b;
      a = b;
      b = r;
    }
    return a;
  }
  static std::uint64_t mul(std::uint64_t a, std::uint64_t b) {
    if (b && a > std::numeric_limits<std::uint64_t>::max() / b)
      throw std::overflow_error("VSOPPM scale arithmetic overflow");
    return a * b;
  }
public:
  VSOPPMScale(std::uint64_t numerator, std::uint64_t denominator)
      : num_(numerator), den_(denominator) {
    if (!num_ || !den_) throw std::invalid_argument("Scale must be positive");
    const auto g = gcd(num_, den_); num_ /= g; den_ /= g;
  }
  std::uint64_t numerator() const { return num_; }
  std::uint64_t denominator() const { return den_; }

  // Compare fractions using continued fractions without cross-product overflow.
  bool operator<(const VSOPPMScale &b) const {
    auto aN=num_, aD=den_, bN=b.num_, bD=b.den_; bool reverse=false;
    for (;;) {
      auto aq=aN/aD, bq=bN/bD;
      if (aq != bq) return reverse ? aq>bq : aq<bq;
      auto ar=aN%aD, br=bN%bD;
      if (!ar || !br) {
        if (!ar && !br) return false;
        return reverse ? br==0 : ar==0;
      }
      aN=aD; aD=ar; bN=bD; bD=br; reverse=!reverse;
    }
  }
  bool permitsLower(std::uint64_t textRun, std::uint64_t patternRun) const {
    return !(VSOPPMScale(textRun,patternRun) < *this);
  }
  bool permitsUpper(std::uint64_t textRun, std::uint64_t patternRun) const {
    return !(*this < VSOPPMScale(textRun,patternRun));
  }
  std::uint64_t floorProduct(std::uint64_t length) const {
    auto g=gcd(length,den_);
    return mul(length/g,num_)/(den_/g);
  }
  std::uint64_t ceilProduct(std::uint64_t length) const {
    auto g=gcd(length,den_);
    auto p=mul(length/g,num_), d=den_/g;
    return p/d + (p%d != 0);
  }
  static VSOPPMScale decimal(const std::string &s) {
    if (s.empty()) throw std::invalid_argument("Empty scale");
    std::uint64_t n=0,d=1; bool dot=false, digit=false; int fractional=0;
    std::size_t i=0;
    if (s[i]=='+') ++i;
    for (;i<s.size() && s[i]!='e' && s[i]!='E';++i) {
      char c=s[i];
      if (c=='.' && !dot) { dot=true; continue; }
      if (c<'0'||c>'9') throw std::invalid_argument("Invalid scale decimal");
      digit=true; n=mul(n,10);
      auto v=static_cast<std::uint64_t>(c-'0');
      if(n>std::numeric_limits<std::uint64_t>::max()-v) throw std::overflow_error("Scale decimal overflow");
      n+=v; if(dot) ++fractional;
    }
    if (!digit || !n) throw std::invalid_argument("Scale must be positive");
    int exponent=0;
    if(i<s.size()) {
      ++i; bool negative=false;
      if(i<s.size() && (s[i]=='+'||s[i]=='-')) {negative=s[i]=='-';++i;}
      if(i==s.size()) throw std::invalid_argument("Invalid exponent");
      for(;i<s.size();++i) {
        if(s[i]<'0'||s[i]>'9'||exponent>100) throw std::invalid_argument("Unsupported exponent");
        exponent=exponent*10+s[i]-'0';
      }
      if(negative) exponent=-exponent;
    }
    int power=exponent-fractional;
    while(power<0 && n%10==0) {n/=10;++power;}
    if(power>19 || power < -19) throw std::overflow_error("Scale representation overflow");
    while(power>0) {n=mul(n,10);--power;}
    while(power<0) {d=mul(d,10);++power;}
    return VSOPPMScale(n,d);
  }
  // Compatibility only: interpret the shortest round-trip decimal of a double.
  // Use decimal("0.07") or VSOPPMScale(7,100) for exact caller intent.
  static VSOPPMScale fromDouble(double value) {
    if(!std::isfinite(value)||value<=0) throw std::invalid_argument("Scale must be finite and positive");
    char buf[64]; auto r=std::to_chars(buf,buf+sizeof(buf),value);
    if(r.ec!=std::errc()) throw std::invalid_argument("Cannot convert scale");
    return decimal(std::string(buf,r.ptr));
  }
};
#endif
