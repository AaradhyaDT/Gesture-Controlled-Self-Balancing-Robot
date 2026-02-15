clc; clear; close all;

%% ================== PHYSICAL PARAMETERS ==================
g = 9.81;

% Mass distribution (kg, m)
m_body = 2.2;  h_body = 0.21;
m_fan  = 0.10; h_fan  = 0.14;
m_batt = 0.20; h_batt = 0.07;
m_ctrl = 0.08; h_ctrl = 0.10;

m = m_body + m_fan + m_batt + m_ctrl;
L = (m_body*h_body + m_fan*h_fan + m_batt*h_batt + m_ctrl*h_ctrl) / m;
I = m_body*h_body^2 + m_fan*h_fan^2 + m_batt*h_batt^2 + m_ctrl*h_ctrl^2;

%% ================== MOTOR + WHEEL ==================
R  = 2.0;        % motor resistance (ohm)
Kt = 0.12;       % torque constant (Nm/A)
Ke = 0.12;       % back EMF
r  = 0.03;       % wheel radius (m)
gear = 30;

Vmax = 12;       % battery voltage

%% ================== CONTROL GAINS ==================
Kp = 45;
Ki = 1.2;
Kd = 0.7;
Kff = 3;

%% ================== SIMULATION ==================
dt = 0.002;
T  = 5;
t  = 0:dt:T;

theta = zeros(size(t));
theta_dot = zeros(size(t));
u_hist = zeros(size(t));
V_hist = zeros(size(t));

theta(1) = deg2rad(10);

%% ================== FALL LIMIT ==================
theta_fall = deg2rad(30);

%% ================== SENSOR MODEL ==================
angle_noise = 0.002;
gyro_noise  = 0.01;
alpha = 0.98;  % complementary filter

theta_est = 0;
theta_dot_est = 0;

%% ================== FRICTION & DEADZONE ==================
deadzone = 0.4;
friction = 0.25;

%% ================== PERFORMANCE ==================
integral = 0;
prev_error = 0;
fallen = false;

%% ================== LOOP ==================
for k = 1:length(t)-1

    if abs(theta(k)) > theta_fall
        fallen = true;
        theta(k+1:end) = NaN;
        disp(['Robot fell at t = ',num2str(t(k)),' s']);
        break;
    end

    %% ---- Gesture reference (forward/back command)
    theta_ref = deg2rad(5*sin(0.5*t(k)));

    %% ---- Sensor noise
    theta_meas = theta(k) + angle_noise*randn;
    gyro_meas  = theta_dot(k) + gyro_noise*randn;

    %% ---- Complementary filter
    theta_est = alpha*(theta_est + gyro_meas*dt) ...
               + (1-alpha)*theta_meas;
    theta_dot_est = gyro_meas;

    %% ---- PID
    error = theta_est - theta_ref;
    integral = integral + error*dt;
    integral = max(min(integral,3),-3);
    derivative = (error - prev_error)/dt;

    V = Kp*error + Ki*integral + Kd*derivative ...
        + Kff*theta_dot_est;

    V = max(min(V,Vmax),-Vmax);
    V_hist(k) = V;

    %% ---- Motor dynamics
    I_motor = (V - Ke*theta_dot(k)) / R;
    tau = Kt * I_motor * gear;

    %% ---- Deadzone + friction
    if abs(tau) < deadzone
        tau = 0;
    end
    tau = tau - friction*sign(theta_dot(k));

    %% ---- Disturbance
    disturbance = 0.4*sin(4*t(k));

    %% ---- Dynamics
    theta_ddot = (m*g*L*theta(k) - tau + disturbance) / I;

    theta_dot(k+1) = theta_dot(k) + theta_ddot*dt;
    theta(k+1) = theta(k) + theta_dot(k+1)*dt;

    u_hist(k) = tau;
    prev_error = error;
end

%% ================== PERFORMANCE METRICS ==================
overshoot = max(abs(rad2deg(theta)));
energy = sum(u_hist.^2)*dt;
settling_idx = find(abs(rad2deg(theta)) < 1,1);

fprintf('\n===== PERFORMANCE =====\n');
fprintf('Overshoot: %.2f deg\n',overshoot);
fprintf('Energy usage: %.2f J\n',energy);
if ~isempty(settling_idx)
    fprintf('Settling time: %.2f s\n',t(settling_idx));
end

%% ================== PLOTS ==================
figure('Color','w');

subplot(3,1,1)
plot(t,rad2deg(theta),'LineWidth',2); grid on;
yline(rad2deg(theta_fall),'r--','Fall limit');
ylabel('Angle (deg)');
title('Tilt Response');

subplot(3,1,2)
plot(t,V_hist,'LineWidth',2); grid on;
ylabel('Voltage (V)');
title('Motor Command');

subplot(3,1,3)
plot(t,u_hist,'LineWidth',2); grid on;
xlabel('Time (s)');
ylabel('Torque (Nm)');
title('Motor Torque');

if fallen
    sgtitle('Robot Fell – Realistic Simulation');
else
    sgtitle('Stable Gesture-Controlled Self-Balancing Robot');
end
