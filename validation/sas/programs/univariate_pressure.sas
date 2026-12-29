/* univariate_pressure. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data univariate_pressure;
  input patient $ systolic diastolic @@;
datalines;
CK 120 50 SS 96 60 FR 100 70 CP 120 75 BL 140 90 ES 120 70 CP 165 110 JI 110 40 MC 119 66 FC 125 76 RW 133 60 KD 108 54 DS 110 50 JW 130 80 BH 120 65 JW 134 80 SB 118 76 NS 122 78 GS 122 70 AB 122 78 EC 112 62 HH 122 82
;
%start(univariate_pressure)
%keep(BasicMeasures Quantiles TrimmedMeans WinsorizedMeans RobustScale)
proc univariate data=univariate_pressure trimmed=1 .1 3 winsorized=.1 robustscale;
  var systolic diastolic;
run;
%done()
%show
