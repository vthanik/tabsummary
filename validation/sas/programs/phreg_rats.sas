/* phreg_rats. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data phreg_rats;
  input days died group @@;
datalines;
143 1 0 164 1 0 188 1 0 188 1 0 190 1 0 192 1 0 206 1 0 209 1 0 213 1 0 216 1 0 220 1 0 227 1 0 230 1 0 234 1 0 246 1 0 265 1 0 304 1 0 216 0 0 244 0 0 142 1 1 156 1 1 163 1 1 198 1 1 205 1 1 232 1 1 232 1 1 233 1 1 233 1 1 233 1 1 233 1 1 239 1 1 240 1 1 261 1 1 280 1 1 280 1 1 296 1 1 296 1 1 323 1 1 204 0 1 344 0 1
;
%start(phreg_rats)
%keep(FitStatistics GlobalTests ParameterEstimates)
proc phreg data=phreg_rats;
  model days*died(0)=group / ;
run;
%done()
%keep(FitStatistics GlobalTests ParameterEstimates)
proc phreg data=phreg_rats;
  model days*died(0)=group / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%keep(FitStatistics GlobalTests ParameterEstimates)
proc phreg data=phreg_rats;
  model days*died(0)=group / ties=efron;
run;
%done(efron)
%keep(FitStatistics GlobalTests ParameterEstimates)
proc phreg data=phreg_rats;
  model days*died(0)=group / ties=exact;
run;
%done(exact)
%show
