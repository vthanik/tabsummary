/* npar1way_two_doses. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data npar1way_gossypol;
  input dose n;
  do i=1 to n;
  input gain @@;
  output; end;
  drop i n;
datalines;
0 16
228 229 218 216 224 208 235 229 233 219 224 220 232 200 208 232
0.04 11
186 229 220 208 228 198 222 273 216 198 213
0.07 12
179 193 183 180 143 204 114 188 178 134 208 196
0.10 17
130 87 135 116 118 165 151 59 126 64 78 94 150 160 122 110 178
0.13 11
154 130 130 118 118 104 112 134 98 100 104
;
data npar1way_two_doses;
  set npar1way_gossypol;
  if dose<0.05;
run;
%start(npar1way_two_doses)
%keep(ANOVA WilcoxonScores WilcoxonTest KruskalWallisTest)
proc npar1way data=npar1way_two_doses anova wilcoxon;
  class dose;
  var gain;
run;
%done()
%keep(WilcoxonScores WilcoxonTest)
proc npar1way data=npar1way_two_doses wilcoxon correct=no;
  class dose;
  var gain;
run;
%done(no correction)
%show
