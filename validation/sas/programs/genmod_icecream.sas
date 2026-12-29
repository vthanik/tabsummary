/* genmod_icecream. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data genmod_icecream;
  do brand='ice1','ice2','ice3';
  do taste='vg','g ','m ','b ','vb';
  input count @@;
  output; end; end;
datalines;
70 71 151 30 46 20 36 130 74 70 50 55 140 52 50
;
%start(genmod_icecream)
%keep(ParameterEstimates Estimates ModelFit)
proc genmod data=genmod_icecream rorder=data;
  freq count;
  class brand;
  model taste=brand / dist=multinomial link=cumlogit aggregate=brand type1 ;
  estimate 'ice1 / ice2' brand 1 -1 / exp;
  estimate 'ice1 / ice3' brand 1 0 -1 / exp;
  estimate 'ice2 / ice3' brand 0 1 -1 / exp;
run;
%done()
%keep(ParameterEstimates Estimates ModelFit)
proc genmod data=genmod_icecream rorder=data;
  freq count;
  class brand;
  model taste=brand / dist=multinomial link=cumlogit aggregate=brand type1 converge=1e-12;
  estimate 'ice1 / ice2' brand 1 -1 / exp;
  estimate 'ice1 / ice3' brand 1 0 -1 / exp;
  estimate 'ice2 / ice3' brand 0 1 -1 / exp;
run;
%done(tight)
%keep(ParameterEstimates)
proc logistic data=genmod_icecream rorder=data;
  freq count;
  class brand / param=glm;
  model taste=brand;
run;
%done(logistic)
%keep(ParameterEstimates)
proc logistic data=genmod_icecream rorder=data;
  freq count;
  class brand / param=glm;
  model taste=brand / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(logistic tight)
%show
