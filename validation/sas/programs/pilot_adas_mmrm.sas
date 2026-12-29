/* pilot_adas_mmrm. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data pilot_adas_mmrm;
  length arm $8;
  input a $ site $ base c1-c3 @@;
  id=_n_;
  arm=scan('Placebo Low High',index('PLH',trim(a)));
  array c c1-c3;
  do visit=8,16,24;
  change=c(visit/8);
  if change>. then output; end;
  drop c1-c3 a;
datalines;
P 701 13 -5 -2 -5 P 701 13 -5 . -1 H 701 3 -1 1 0 L 701 7 1 . 0 H 701 11 1 3 0 P 701 10 4 . 9 L 701 56.7241379310345 -2.72413793103448 -7.72413793103448 -5.72413793103448 L 701 7 -2 . 2 L 701 10 4 . 0 P 701 26 -7 -9 -11 P 701 19 -7 -7 -5 H 701 13 7 9 5 H 701 11 -1 . . H 701 5 1 1 2 P 701 48 -1 7 4 H 701 30 1 . . H 701 32 7 . 6 L 701 8 0 . -1 L 701 9 3 6 3 P 701 22 -2 -2 -6 L 701 55 7 . . P 701 7 0 -2 -1 H 701 9 0 -3 -4 H 701 12 0 2 . H 701 9 4 -1 -2 L 701 9 5 . 0 H 701 7 3 . -1 L 701 13 9 -1 5 L 701 10 4 0 1 L 701 7 -1 . . P 701 13 4 0 6 H 701 12 -3 . -1 P 701 15 3 7 3 H 701 11 1 2 -2 P 701 44 0 . 15 P 701 12 1 6 5 P 701 21 5 8 11 L 701 33 1 . . P 701 12 8 3 14 L 701 29 7 1 -9 H 701 6 2 . 3 L 900 9 2 -1 . P 703 14 -5 -7 -5 H 703 6 4 . . L 703 42 -6 -3 -3 P 703 31 -12 -17 -8 L 703 35 -12 -4 -9 P 703 61 0.551724137931032 . . L 703 11 3 . . L 703 44 -2 . . P 703 23 4 -2 -3 H 703 49 -3 -7.96551724137931 -6.75862068965517 H 703 19 -1 0 . P 703 5 2 7 6 H 703 57 4.55172413793103 . . L 703 51 2 2.10344827586207 -11 H 703 25 -1 2 -6 H 704 15 6 . . L 704 22 4 . . P 704 26 -3 4 . H 704 27 3 . . L 704 19 6 . . H 704 21 13 . . H 704 26 -2 . . H 704 17 4 3 1 L 704 21 1 -2 -1 L 704 27 3 . . P 704 19 5 -2 6 L 704 19 -3 3 1 P 704 21 -5 0 4 L 704 22 4 3 2 P 704 32 5 6 . H 704 17 2 . . P 704 25 -1 . . H 704 18 6 . . L 704 20 6 12 . H 704 14 -2 . . P 704 17 2 0 1 P 704 17 0 1 2 P 704 20 1 . . P 704 8 5 7 . L 705 5 0 3 3 P 705 29 -6 -5.7 -1 L 705 10 -2 . . H 705 5 0 1 -1 H 705 14 -6 3 . P 705 50 -8 2 6 L 705 17 -9 . -7 H 705 14 2 3 . H 705 27 -1 . . P 705 24 -7 23 0 L 705 20 1 -1 9 L 705 19 0 -5 -8 P 900 31 4 9.33 4 H 900 18 3 . 13 L 900 29 2 . -6 L 900 17 3 . . P 900 21 -1 8 16 L 708 25 14 . . L 708 12 -1 . . L 708 17 2 -1 7 P 708 26 2 6 0 P 708 18 11 . . P 708 37 -1 -7 -7 H 708 47 -3 -3 . H 708 23 4 . . P 708 48 1 1 -1 L 708 22 3 . . P 708 38.6206896551724 5.37931034482759 4.82758620689656 15.6896551724138 P 708 29 1 7 5 L 708 12 2 13 . P 708 28 -4 0 -1 H 708 30 4 1 4 P 708 13 1 -2 -2 H 708 18 0 . . L 708 41 -1 2 -4 L 708 26 2 . . P 708 19 2 5 -5 H 708 24 4 1 3 L 708 17 3 . . P 709 28 6 13 5.79310344827586 L 709 17 -3 1 -2 H 709 26 0 3 9 L 709 24 2 0 . P 709 17 0 4 4 H 709 25 4 10 13 L 709 39.8275862068966 1.20689655172414 . . H 709 18 -1 . . L 709 25 9 5 . H 709 17 -6 -7 . P 709 15 6 4 . L 709 29 -4 . . P 709 51 9 12 7 P 709 31 -1 2 . H 709 26 3 -3 3 P 709 21 5 6 2 L 709 43.448275862069 2.41379310344827 4.82758620689655 2.41379310344827 H 709 51 -0.310344827586206 . . P 709 18 -5 -2 -1 H 709 30 1 . . L 710 16 4 . . H 710 30 6 7 1 P 710 19 -2 4 0 L 710 29 2 . . L 710 15 7 . . P 710 15 1 2 -1 H 710 46 4 3 . P 710 21 1 2 2 P 710 25 6 0 6 H 710 10 1 . . L 710 49 1 . . L 710 18 4 . . P 710 15 -2 -4 -2 H 710 36 5 8 1 L 710 11 -3 -3 -1 H 710 14 1 4 7 P 710 32 0 3 . L 710 38 2 . . H 710 30 1 . . L 710 37 2 . . P 710 28 4 0 . H 710 17 -1 -2 1 L 710 28 5 8 . P 710 42 2 7 4 L 710 27 -5 -6 . H 710 8 2 1 0 H 900 28 -5 . -4.66666666666667 P 900 25 -5 -7 -1 L 900 11 -1 . -2 L 713 20 3 5 12 L 713 30 1 -1 2 H 713 17 -7 -10 -1 P 713 12 4 5 2 H 713 16 -1 0 2 P 713 47 6 6 10 P 713 10 -1 2 4 L 713 19 3 -1 -1 P 900 25 -3 1 -7 L 900 21 7 . . L 900 25 2 3 -2 H 900 25 -7 -1 -4 P 900 31 -7 2 0 H 900 17 -2 . . L 900 14 7 -2 6 L 900 14 4 . 1 P 900 16 7 -3 5 H 900 31 0 . . H 900 8 1 . . P 900 18 1 -1 6 L 900 51 0 . 0 P 716 15 3 -3 1 P 716 41 9 7 11 H 716 24 -3 . . P 716 21 3 -1 9 L 716 30 1 -3 12 H 716 16 3 . -4 L 716 48 1 . 8.72413793103448 L 716 20 0 6 -2 P 716 12 0 0 1 L 716 27 3 -2 4 L 716 10 10 7 12 P 716 15 -3 -3 1 L 716 32 -4 -1 -5 P 716 5 0 1 0 H 716 16 1 4 7 H 716 10 6 . . L 716 36 3 2 9 P 716 37 16 . . L 716 44 2 2 8 H 716 19 1 9 4 H 716 18 0 . . H 716 13 3 5 5 P 716 12 3 4 8 H 716 22 -8 -11 -6 L 900 52 2 1 -5 H 900 32 2 5 6 H 900 17 -4 -7 -2 P 900 21 3 . . P 900 19 5 . . H 900 37 3 3 5 L 900 19 -4 -1 5 L 718 23 6 . 17 L 718 35 -3 . 1 H 718 42 0 -3 2 P 718 40 -2 3 -10 P 718 14 4 3 6 L 718 20 4 . 5 P 718 49 3 . 1 L 718 20 9 4 5 L 718 25 -2 1 3 H 718 40 4 . 5 P 718 37 -6 -9 -5 H 718 27 1 -3 . H 718 15 1 . 7
;
%start(pilot_adas_mmrm)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm ;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=kr;
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done()
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm convh=1e-12 maxiter=100;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=kr;
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done(tight)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm convh=1e-12 maxiter=100;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=kr2;
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done(kr2)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm ;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=kr2;
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done(kr2 default)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm ;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=kr(firstorder);
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done(first order)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm convh=1e-12 maxiter=100;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=satterthwaite;
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done(satterthwaite)
%keep(CovParms FitStatistics Tests3 LSMeans Diffs LRT)
proc mixed data=pilot_adas_mmrm convh=1e-12 maxiter=100;
  class id arm site visit;
  model change=arm site visit arm*visit base base*visit / ddfm=bw;
  repeated visit / subject=id type=un;
  lsmeans arm / diff cl;
run;
%done(between-within)
%keep(Tests3)
proc mixed data=pilot_adas_mmrm convh=1e-12 maxiter=100;
  class id arm(ref='High') site(ref='701') visit(ref='8');
  model change=arm site visit arm*visit base base*visit / ddfm=satterthwaite;
  repeated visit / subject=id type=un;
run;
%done(first level last)
%show
