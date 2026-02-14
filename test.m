clc; clear; close all;

%% ===== Physical Constants =====
g = 9.81;

%% ===== Mass Distribution =====
m_body = 2.2;  h_body = 0.21;
m_fan  = 0.10; h_fan  = 0.14;
m_batt = 0.20; h_batt = 0.07;
m_ctrl = 0.08; h_ctrl = 0.10;

%% ===== Combined System =====
m = m_body + m_fan + m_batt + m_ctrl;
L = (m_body*h_body + m_fan*h_fan + m_batt*h_batt + m_ctrl*h_ctrl) / m;
I = m_body*h_body^2 + m_fan*h_fan^2 + m_batt*h_batt^2 + m_ctrl*h_ctrl^2;

%% ===== Control Gains =====
Kp = 45; Ki = 1; Kd = 0.6; Kff = 3;

%% ===== Simulation Settings =====
dt = 0.002; T = 2; t = 0:dt:T;
theta     = zeros(size(t));
theta_dot = zeros(size(t));
u_hist    = zeros(size(t));
integral   = 0; prev_error = 0;

%% ===== Initial Condition =====
theta(1) = deg2rad(5);   % test large angle

%% ===== Actuator Limits & Fall =====
u_max = 15;
theta_fall = deg2rad(30); % limit for upright
fallen = false;

%% ===== Simulation Loop =====
for k = 1:length(t)-1
    % ---- Check if robot has fallen ----
    if abs(theta(k)) > theta_fall
        fallen = true;
        % After fall, set NaN to clearly show instability
        theta(k+1:end)     = NaN;
        theta_dot(k+1:end) = NaN;
        u_hist(k+1:end)    = NaN;
        disp(['Robot has fallen at t = ', num2str(t(k)), ' s']);
        break;
    end

    % ---- PID Control ----
    error = theta(k);
    integral = integral + error*dt;
    integral = max(min(integral,3),-3);
    derivative = (error - prev_error)/dt;

    u = Kp*error + Ki*integral + Kd*derivative + Kff*theta_dot(k);
    u = max(min(u,u_max),-u_max);
    u_hist(k) = u;

    % ---- Dynamics ----
    theta_ddot = (m*g*L*theta(k) - u)/I;

    % ---- Integrate ----
    theta_dot(k+1) = theta_dot(k) + theta_ddot*dt;
    theta(k+1)     = theta(k) + theta_dot(k+1)*dt;

    prev_error = error;
end

%% ===== Plot =====
figure('Color','w');

subplot(2,1,1)
plot(t, rad2deg(theta), 'LineWidth',2); hold on;
if fallen
    yline(rad2deg(theta_fall),'r--','Fall Limit');
    scatter(t(find(isnan(theta),1)),rad2deg(theta_fall),'r','filled','DisplayName','Fall');
end
grid on; xlabel('Time (s)'); ylabel('Tilt Angle (deg)');
title('Robot Tilt Angle Response');

subplot(2,1,2)
plot(t, u_hist, 'LineWidth',2); hold on;
if fallen
    scatter(t(find(isnan(u_hist),1)),u_max,'r','filled');
end
grid on; xlabel('Time (s)'); ylabel('Motor Torque (Nm)');
title('Motor Torque vs Time');

if fallen
    sgtitle('Robot Fell — Instability Shown in Graph');
else
    sgtitle('Stable Upright Balancing');
end
