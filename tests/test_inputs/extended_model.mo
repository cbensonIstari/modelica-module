within Examples;
model DCMotorExtended
  extends DCMotor;
  parameter Real Ke = 0.01 "Back-EMF constant [V.s/rad]";
  annotation(experiment(StartTime=0, StopTime=10, Tolerance=1e-6, Interval=0.01));
end DCMotorExtended;
