clc; clear; close all;

%% ===== Physical Parameters =====
g = 9.81;

% Robot body
m_r = 2.5;        % robot mass without fan (kg)
L_r = 0.21;       % CoM height of robot body (m)

% DC Fan
m_f = 0.10;       % fan mass (kg)
h_f = 0.30;       % fan mounting height (m)

% Combined system
m = m_r + m_f;    
L = (m_r*L_r + m_f*h_f) / m;

I = m_r*L_r^2 + m_f*h_f^2;

%% ===== Control Gains =====
Kp = 45;
Ki = 1;
Kd = 0.6;
Kff = 3;

%% ===== Simulation Settings =====
dt = 0.002;
T  = 2;
t  = 0:dt:T;

theta     = zeros(size(t));
theta_dot = zeros(size(t));
u_hist    = zeros(size(t));

integral   = 0;
prev_error = 0;

%% ===== Initial Condition =====
theta(1) = deg2rad(25);   % try 15, 25, 30

%% ===== Actuator Limits =====
u_max = 15;

%% ===== Fall Limit =====
theta_fall = deg2rad(30);
fallen = false;

%% ===== Simulation Loop =====
for k = 1:length(t)-1

    % ---- Fall detection ----
    if abs(theta(k)) > theta_fall
        fallen = true;
        theta(k+1:end)     = theta(k);
        theta_dot(k+1:end) = 0;
        u_hist(k+1:end)    = 0;
        disp('Robot has fallen — recovery impossible.');
        break;
    end

    % ---- Error ----
    error = theta(k);

    % ---- PID ----
    integral = integral + error*dt;
    integral = max(min(integral, 3), -3);

    derivative = (error - prev_error)/dt;

    % ---- Control ----
    u = Kp*error + Ki*integral + Kd*derivative ...
        + Kff*theta_dot(k);

    u = max(min(u, u_max), -u_max);
    u_hist(k) = u;

    % ---- Dynamics (local validity) ----
    theta_ddot = (m*g*L*theta(k) - u) / I;

    % ---- Integrate ----
    theta_dot(k+1) = theta_dot(k) + theta_ddot*dt;
    theta(k+1)     = theta(k) + theta_dot(k+1)*dt;

    prev_error = error;
end

%% ===== Plots =====
figure('Color','w');

subplot(2,1,1)
plot(t, rad2deg(theta), 'LineWidth', 2);
grid on;
ylabel('Tilt Angle (deg)');
title('Tilt Response with Added DC Fan');

subplot(2,1,2)
plot(t, u_hist, 'LineWidth', 2);
grid on;
xlabel('Time (s)');
ylabel('Torque (Nm)');
title('Control Effort');

if fallen
    sgtitle('Robot Fell — Increased CoM Height');
else
    sgtitle('Stable Balancing with Added Fan');
end
