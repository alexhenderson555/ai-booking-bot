(function () {
  "use strict";

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // —— Scroll reveal ——
  if (!prefersReducedMotion) {
    const revealEls = document.querySelectorAll("[data-reveal]");
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((en) => {
          if (en.isIntersecting) {
            en.target.classList.add("is-visible");
            io.unobserve(en.target);
          }
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.05 }
    );
    revealEls.forEach((el) => io.observe(el));
  } else {
    document.querySelectorAll("[data-reveal]").forEach((el) => el.classList.add("is-visible"));
  }

  // —— Smooth anchor scroll ——
  document.querySelectorAll('a[href^="#"]').forEach((a) => {
    a.addEventListener("click", (e) => {
      const id = a.getAttribute("href");
      if (id === "#") return;
      // Special handling for method toggle
      if (a.classList.contains("js-toggle-method")) {
        e.preventDefault();
        const methodBlock = document.getElementById("method");
        if (methodBlock) {
          const isHidden = methodBlock.style.display === "none";
          methodBlock.style.display = isHidden ? "block" : "none";
          if (isHidden) {
            const top = methodBlock.getBoundingClientRect().top + window.scrollY - 100;
            window.scrollTo({ top, behavior: prefersReducedMotion ? "auto" : "smooth" });
          }
        }
        return;
      }
      const el = document.querySelector(id);
      if (!el) return;
      e.preventDefault();
      const top = el.getBoundingClientRect().top + window.scrollY - 80;
      window.scrollTo({ top, behavior: prefersReducedMotion ? "auto" : "smooth" });
    });
  });

  // —— Slider outputs ——
  const manualSlider = document.getElementById("manualPercent");
  const manualOut = document.getElementById("manualPercentOut");
  const noShowSlider = document.getElementById("noShowPercent");
  const noShowOut = document.getElementById("noShowPercentOut");
  const cancellationSlider = document.getElementById("cancellationPercent");
  const cancellationOut = document.getElementById("cancellationPercentOut");

  if (manualSlider && manualOut) {
    manualSlider.addEventListener("input", () => {
      manualOut.textContent = manualSlider.value + "%";
    });
  }

  if (noShowSlider && noShowOut) {
    noShowSlider.addEventListener("input", () => {
      noShowOut.textContent = noShowSlider.value + "%";
    });
  }

  if (cancellationSlider && cancellationOut) {
    cancellationSlider.addEventListener("input", () => {
      cancellationOut.textContent = cancellationSlider.value + "%";
    });
  }

  // —— Niche labels ——
  const nicheLabels = {
    beauty: "Салон красоты",
    barbershop: "Барбершоп",
    clinic: "Клиника / Стоматология",
    auto: "Автосервис",
    fitness: "Фитнес / Йога",
    education: "Репетиторы / Курсы",
    vet: "Ветеринария",
    psychology: "Психология / психотерапия",
    massage: "Массаж / СПА",
    nails: "Маникюр / педикюр",
    lashes_brows: "Брови / ресницы / PMU",
    cosmetology: "Косметолог (кабинет)",
    photo: "Фото / фотостудия",
    tattoo: "Тату / пирсинг",
    grooming: "Зоосалон / груминг",
    law: "Юридические консультации",
    accounting: "Бухгалтер / финансы для бизнеса",
    optics: "Оптика (подбор / приём)",
    cleaning: "Клининг",
    repair: "Ремонт техники / мастер на час",
    other: "Другое",
  };

  // —— City cost multipliers ——
  const cityMultipliers = {
    moscow: { admin: 1.4, rent: 1.6, name: "Москва" },
    spb: { admin: 1.2, rent: 1.3, name: "Санкт-Петербург" },
    million: { admin: 1.0, rent: 1.0, name: "Город-миллионник" },
    large: { admin: 0.85, rent: 0.8, name: "Крупный город" },
    medium: { admin: 0.7, rent: 0.6, name: "Средний город" },
    small: { admin: 0.55, rent: 0.45, name: "Малый город" },
  };

  /**
   * Типовые входные значения по нише (база: «город-миллионник», без повторного учёта cityMultipliers).
   * Сверка 2025–2026: средние чеки (розница/ОФД), зарплата админа и аренда — индексация ~+10–12% к прошлым ориентирам;
   * маржа/ручные записи/неявки — по нишевой логике и бенчмаркам в PDF. Подробно: NICHE-SOURCES.md.
   */
  const nicheDefaults = {
    beauty: {
      masters: 3,
      avgCheck: 2600,
      bookingsDay: 16,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 60,
      adminSalary: 50500,
      rentCost: 88000,
      avgMargin: 46,
      repeatRate: 59,
      manualPercent: 65,
      noShowPercent: 9,
      cancellationPercent: 9,
      timePerBooking: 3,
    },
    barbershop: {
      masters: 2,
      avgCheck: 2050,
      bookingsDay: 22,
      workHours: 11,
      workDays: 6,
      avgServiceTime: 45,
      adminSalary: 47000,
      rentCost: 72000,
      avgMargin: 50,
      repeatRate: 49,
      manualPercent: 55,
      noShowPercent: 10,
      cancellationPercent: 7,
      timePerBooking: 2,
    },
    clinic: {
      masters: 4,
      avgCheck: 8800,
      bookingsDay: 19,
      workHours: 9,
      workDays: 6,
      avgServiceTime: 45,
      adminSalary: 54000,
      rentCost: 105000,
      avgMargin: 36,
      repeatRate: 73,
      manualPercent: 40,
      noShowPercent: 6,
      cancellationPercent: 12,
      timePerBooking: 5,
    },
    auto: {
      masters: 3,
      avgCheck: 7200,
      bookingsDay: 9,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 120,
      adminSalary: 45000,
      rentCost: 77000,
      avgMargin: 40,
      repeatRate: 37,
      manualPercent: 50,
      noShowPercent: 8,
      cancellationPercent: 13,
      timePerBooking: 4,
    },
    fitness: {
      masters: 2,
      /* Чек: ориентир по чековым данным на покупку в зале (абонемент/пакет; CheckIndex ~4,1 тыс.); не «разовое занятие». */
      avgCheck: 2350,
      bookingsDay: 20,
      workHours: 12,
      workDays: 7,
      avgServiceTime: 55,
      adminSalary: 43000,
      rentCost: 121000,
      avgMargin: 53,
      repeatRate: 63,
      manualPercent: 33,
      noShowPercent: 13,
      cancellationPercent: 15,
      timePerBooking: 2,
    },
    education: {
      masters: 2,
      avgCheck: 2300,
      bookingsDay: 12,
      workHours: 8,
      workDays: 5,
      avgServiceTime: 60,
      adminSalary: 39000,
      rentCost: 50000,
      avgMargin: 71,
      repeatRate: 56,
      manualPercent: 60,
      noShowPercent: 7,
      cancellationPercent: 9,
      timePerBooking: 3,
    },
    vet: {
      masters: 3,
      avgCheck: 3240,
      bookingsDay: 14,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 35,
      adminSalary: 49000,
      rentCost: 97000,
      avgMargin: 38,
      repeatRate: 65,
      manualPercent: 46,
      noShowPercent: 9,
      cancellationPercent: 11,
      timePerBooking: 4,
    },
    psychology: {
      masters: 2,
      avgCheck: 5200,
      bookingsDay: 8,
      workHours: 8,
      workDays: 5,
      avgServiceTime: 60,
      adminSalary: 36000,
      rentCost: 57000,
      avgMargin: 77,
      repeatRate: 69,
      manualPercent: 50,
      noShowPercent: 12,
      cancellationPercent: 16,
      timePerBooking: 5,
    },
    massage: {
      masters: 3,
      avgCheck: 2900,
      bookingsDay: 11,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 90,
      adminSalary: 45000,
      rentCost: 101000,
      avgMargin: 44,
      repeatRate: 45,
      manualPercent: 48,
      noShowPercent: 10,
      cancellationPercent: 11,
      timePerBooking: 3,
    },
    nails: {
      masters: 3,
      avgCheck: 1950,
      bookingsDay: 20,
      workHours: 11,
      workDays: 6,
      avgServiceTime: 90,
      adminSalary: 48000,
      rentCost: 75000,
      avgMargin: 54,
      repeatRate: 53,
      manualPercent: 62,
      noShowPercent: 9,
      cancellationPercent: 9,
      timePerBooking: 2,
    },
    lashes_brows: {
      masters: 2,
      avgCheck: 2600,
      bookingsDay: 14,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 75,
      adminSalary: 45000,
      rentCost: 64000,
      avgMargin: 56,
      repeatRate: 51,
      manualPercent: 56,
      noShowPercent: 10,
      cancellationPercent: 10,
      timePerBooking: 2,
    },
    cosmetology: {
      masters: 2,
      avgCheck: 6800,
      bookingsDay: 12,
      workHours: 9,
      workDays: 6,
      avgServiceTime: 45,
      adminSalary: 50500,
      rentCost: 90000,
      avgMargin: 40,
      repeatRate: 69,
      manualPercent: 42,
      noShowPercent: 8,
      cancellationPercent: 11,
      timePerBooking: 5,
    },
    photo: {
      masters: 2,
      avgCheck: 8500,
      bookingsDay: 5,
      workHours: 8,
      workDays: 5,
      avgServiceTime: 90,
      adminSalary: 39000,
      rentCost: 79000,
      avgMargin: 64,
      repeatRate: 23,
      manualPercent: 44,
      noShowPercent: 8,
      cancellationPercent: 13,
      timePerBooking: 5,
    },
    tattoo: {
      masters: 2,
      avgCheck: 9000,
      bookingsDay: 4,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 150,
      adminSalary: 42500,
      rentCost: 68000,
      avgMargin: 60,
      repeatRate: 19,
      manualPercent: 38,
      noShowPercent: 12,
      cancellationPercent: 12,
      timePerBooking: 4,
    },
    grooming: {
      masters: 2,
      avgCheck: 2200,
      bookingsDay: 14,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 70,
      adminSalary: 42500,
      rentCost: 57000,
      avgMargin: 46,
      repeatRate: 47,
      manualPercent: 54,
      noShowPercent: 10,
      cancellationPercent: 11,
      timePerBooking: 3,
    },
    law: {
      masters: 2,
      avgCheck: 6000,
      bookingsDay: 10,
      workHours: 9,
      workDays: 5,
      avgServiceTime: 45,
      adminSalary: 56000,
      rentCost: 57000,
      avgMargin: 66,
      repeatRate: 33,
      manualPercent: 36,
      noShowPercent: 6,
      cancellationPercent: 9,
      timePerBooking: 6,
    },
    accounting: {
      masters: 2,
      avgCheck: 4200,
      bookingsDay: 9,
      workHours: 8,
      workDays: 5,
      avgServiceTime: 40,
      adminSalary: 47000,
      rentCost: 42000,
      avgMargin: 73,
      repeatRate: 79,
      manualPercent: 44,
      noShowPercent: 5,
      cancellationPercent: 8,
      timePerBooking: 5,
    },
    optics: {
      masters: 3,
      avgCheck: 6800,
      bookingsDay: 12,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 45,
      adminSalary: 47000,
      rentCost: 101000,
      avgMargin: 32,
      repeatRate: 39,
      manualPercent: 40,
      noShowPercent: 7,
      cancellationPercent: 9,
      timePerBooking: 5,
    },
    cleaning: {
      masters: 4,
      avgCheck: 3900,
      bookingsDay: 8,
      workHours: 9,
      workDays: 6,
      avgServiceTime: 180,
      adminSalary: 54000,
      rentCost: 35000,
      avgMargin: 36,
      repeatRate: 41,
      manualPercent: 66,
      noShowPercent: 9,
      cancellationPercent: 15,
      timePerBooking: 4,
    },
    repair: {
      masters: 3,
      avgCheck: 3800,
      bookingsDay: 10,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 60,
      adminSalary: 45000,
      rentCost: 46000,
      avgMargin: 42,
      repeatRate: 31,
      manualPercent: 58,
      noShowPercent: 11,
      cancellationPercent: 14,
      timePerBooking: 4,
    },
    other: {
      masters: 3,
      avgCheck: 2700,
      bookingsDay: 15,
      workHours: 10,
      workDays: 6,
      avgServiceTime: 60,
      adminSalary: 50500,
      rentCost: 88000,
      avgMargin: 48,
      repeatRate: 51,
      manualPercent: 58,
      noShowPercent: 8,
      cancellationPercent: 9,
      timePerBooking: 3,
    },
  };

  /** Множитель среднего чека к базе «миллионник» (спрос/ценовой уровень). */
  const cityAvgCheckMult = {
    moscow: 1.28,
    spb: 1.12,
    million: 1.0,
    large: 0.93,
    medium: 0.86,
    small: 0.78,
  };

  /** Лёгкая корректировка потока записей от города (плотность спроса). */
  const cityBookingsMult = {
    moscow: 1.12,
    spb: 1.06,
    million: 1.0,
    large: 0.95,
    medium: 0.88,
    small: 0.82,
  };

  function clamp(n, min, max) {
    return Math.min(max, Math.max(min, n));
  }

  function applyCityScaledBookingFields() {
    const nicheEl = document.getElementById("niche");
    const cityEl = document.getElementById("city");
    if (!nicheEl || !cityEl || !nicheEl.value) return;

    const d = nicheDefaults[nicheEl.value] || nicheDefaults.other;
    const ck = cityAvgCheckMult[cityEl.value] ?? 1;
    const bk = cityBookingsMult[cityEl.value] ?? 1;

    const avgEl = document.getElementById("avgCheck");
    const dayEl = document.getElementById("bookingsDay");
    if (avgEl) avgEl.value = String(Math.round(d.avgCheck * ck));
    if (dayEl) dayEl.value = String(clamp(Math.round(d.bookingsDay * bk), 1, 500));
  }

  /** Полный набор типовых полей при смене ниши (город уже выбран — учитываем множители чека и потока). */
  function applyNicheDefaults() {
    const nicheEl = document.getElementById("niche");
    if (!nicheEl || !nicheEl.value) return;

    const d = nicheDefaults[nicheEl.value] || nicheDefaults.other;

    const setNum = (id, v) => {
      const el = document.getElementById(id);
      if (el) el.value = String(v);
    };

    setNum("masters", d.masters);
    setNum("workHours", d.workHours);
    setNum("workDays", d.workDays);
    setNum("avgServiceTime", d.avgServiceTime);
    setNum("adminSalary", d.adminSalary);
    setNum("rentCost", d.rentCost);
    setNum("avgMargin", d.avgMargin);
    setNum("repeatRate", d.repeatRate);
    setNum("timePerBooking", d.timePerBooking);

    applyCityScaledBookingFields();

    const manualSlider = document.getElementById("manualPercent");
    const manualOut = document.getElementById("manualPercentOut");
    if (manualSlider) {
      manualSlider.value = String(d.manualPercent);
      if (manualOut) manualOut.textContent = d.manualPercent + "%";
    }

    const noShowSlider = document.getElementById("noShowPercent");
    const noShowOut = document.getElementById("noShowPercentOut");
    if (noShowSlider) {
      noShowSlider.value = String(d.noShowPercent);
      if (noShowOut) noShowOut.textContent = d.noShowPercent + "%";
    }

    const cancelSlider = document.getElementById("cancellationPercent");
    const cancelOut = document.getElementById("cancellationPercentOut");
    if (cancelSlider) {
      cancelSlider.value = String(d.cancellationPercent);
      if (cancelOut) cancelOut.textContent = d.cancellationPercent + "%";
    }
  }

  const nicheSelect = document.getElementById("niche");
  const citySelect = document.getElementById("city");
  if (nicheSelect) {
    nicheSelect.addEventListener("change", applyNicheDefaults);
  }
  if (citySelect) {
    citySelect.addEventListener("change", applyCityScaledBookingFields);
  }

  // —— Calculate audit ——
  const form = document.getElementById("auditForm");
  const resultsSection = document.getElementById("results");

  // Store calculated data for PDF
  let auditData = null;

  if (form && resultsSection) {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      calculateAudit();
    });
  }

  function calculateAudit() {
    // Collect form values
    const niche = document.getElementById("niche").value;
    const masters = parseInt(document.getElementById("masters").value) || 1;
    const avgCheck = parseInt(document.getElementById("avgCheck").value) || 0;
    const bookingsDay = parseInt(document.getElementById("bookingsDay").value) || 0;
    const workHours = parseInt(document.getElementById("workHours").value) || 10;
    const workDays = parseInt(document.getElementById("workDays").value) || 6;
    const avgServiceTime = parseInt(document.getElementById("avgServiceTime").value) || 60;
    const city = document.getElementById("city").value || "million";
    const adminSalary = parseInt(document.getElementById("adminSalary").value) || 45000;
    const rentCost = parseInt(document.getElementById("rentCost").value) || 80000;
    const avgMargin = parseInt(document.getElementById("avgMargin").value) || 50;
    const repeatRate = parseInt(document.getElementById("repeatRate").value) || 60;
    const manualPercent = parseInt(document.getElementById("manualPercent").value) || 0;
    const noShowPercent = parseInt(document.getElementById("noShowPercent").value) || 0;
    const cancellationPercent = parseInt(document.getElementById("cancellationPercent").value) || 0;
    const timePerBooking = parseInt(document.getElementById("timePerBooking").value) || 5;
    const hasOnline = document.querySelector('input[name="hasOnline"]:checked')?.value === "yes";
    const hasReminders = document.querySelector('input[name="hasReminders"]:checked')?.value === "yes";

    // City multipliers for costs
    const cityMult = cityMultipliers[city] || cityMultipliers.million;

    // Adjusted costs based on city
    const adjustedAdminSalary = Math.round(adminSalary * cityMult.admin);
    const adjustedRent = Math.round(rentCost * cityMult.rent);

    // Calculate metrics
    const daysPerMonth = (workDays / 7) * 30;
    const bookingsMonth = bookingsDay * daysPerMonth;
    const manualBookings = bookingsMonth * (manualPercent / 100);

    // Services per hour based on avg service time
    const servicesPerHour = 60 / avgServiceTime;

    // 1. No-show losses (only margin is lost, not full check)
    const noShowBookings = Math.round(bookingsMonth * (noShowPercent / 100));
    const noShowLoss = Math.round(noShowBookings * avgCheck);
    const noShowMarginLoss = Math.round(noShowLoss * (avgMargin / 100));

    // 2. Cancellation analysis
    const cancellationBookings = Math.round(bookingsMonth * (cancellationPercent / 100));
    const lateCancel = Math.round(cancellationBookings * 0.4); // 40% cancel too late to refill
    const lateCancelLoss = Math.round(lateCancel * avgCheck * (avgMargin / 100));

    // 3. Manual booking time (hours/month) - using adjusted salary
    const manualHours = Math.round((manualBookings * timePerBooking) / 60);
    const adminHourlyRate = Math.round(adjustedAdminSalary / (workHours * daysPerMonth));
    const adminBookingCost = manualHours * adminHourlyRate;

    // 4. After-hours missed revenue (нет онлайн-записи: телефон/админ недоступны вне смены)
    // Раньше было фикс. 15% от всех записей — завышало: большинство обращений днём, когда офис открыт.
    // Сейчас: доля «закрытых» календарных часов × низкий коэффициент спроса вне смены (запись не равномерна по суткам).
    const calendarHoursPerWeek = 7 * 24;
    const openHoursPerWeek = workDays * workHours;
    const closedTimeShare = Math.max(0, Math.min(1, 1 - openHoursPerWeek / calendarHoursPerWeek));
    const OFF_HOURS_DEMAND_FACTOR = 0.14;
    const afterHoursPercent = hasOnline
      ? 3
      : Math.min(12, Math.max(2, Math.round(closedTimeShare * OFF_HOURS_DEMAND_FACTOR * 100)));
    const afterHoursBookings = Math.round(bookingsMonth * (afterHoursPercent / 100));
    const afterHoursLoss = Math.round(afterHoursBookings * avgCheck * (avgMargin / 100));

    // 5. Reminder potential (reduce no-shows by 60% if no reminders)
    const reminderPotential = hasReminders ? 0.2 : 0.6;
    const reminderSavings = Math.round(noShowLoss * reminderPotential);

    // 6. Capacity and load calculation (proper)
    const slotsPerMasterPerDay = Math.floor(workHours * servicesPerHour);
    const totalSlotsMonth = slotsPerMasterPerDay * daysPerMonth * masters;
    const loadPercent = Math.min(100, Math.round((bookingsMonth / totalSlotsMonth) * 100));
    const unusedSlots = Math.max(0, totalSlotsMonth - bookingsMonth);
    const unusedCapacityValue = Math.round(unusedSlots * avgCheck * (avgMargin / 100) * 0.3); // 30% could realistically be filled

    // 7. LTV calculation (lifetime value)
    const avgVisitsPerYear = repeatRate > 0 ? Math.round(12 * (repeatRate / 100) / (1 - repeatRate / 100 + 0.1)) : 1;
    const customerLTV = avgCheck * avgVisitsPerYear;
    const lostCustomerValue = Math.round(noShowBookings * 0.15 * customerLTV); // 15% of no-shows never return

    // 8. Rent analysis - using adjusted rent
    const rentPerBooking = bookingsMonth > 0 ? Math.round(adjustedRent / bookingsMonth) : 0;
    const rentPercentOfCheck = bookingsMonth > 0 ? Math.round((rentPerBooking / avgCheck) * 100) : 0;
    // Rent loss from unused capacity (part of rent is wasted on empty slots)
    const rentLossFromUnused = Math.round(adjustedRent * (1 - loadPercent / 100) * 0.5);

    // Total losses
    const totalDirectLoss = noShowMarginLoss + lateCancelLoss + afterHoursLoss;
    const totalOperationalCost = adminBookingCost + rentLossFromUnused;
    const totalOpportunityCost = unusedCapacityValue + lostCustomerValue;
    const totalLoss = totalDirectLoss + totalOperationalCost;
    const totalLossYear = totalLoss * 12;

    // Revenue metrics
    const monthlyRevenue = bookingsMonth * avgCheck;
    const monthlyProfit = Math.round(monthlyRevenue * (avgMargin / 100) - adjustedRent - adjustedAdminSalary);
    const lossPercent = monthlyRevenue > 0 ? Math.round((totalLoss / monthlyRevenue) * 100) : 0;

    // Store for PDF
    auditData = {
      niche: nicheLabels[niche] || niche,
      nicheId: niche,
      masters,
      avgCheck,
      bookingsDay,
      workHours,
      workDays,
      avgServiceTime,
      city: cityMultipliers[city]?.name || city,
      cityId: city,
      adminSalary,
      adjustedAdminSalary,
      rentCost,
      adjustedRent,
      avgMargin,
      repeatRate,
      manualPercent,
      noShowPercent,
      cancellationPercent,
      timePerBooking,
      hasOnline,
      hasReminders,
      afterHoursPercent,
      metrics: {
        bookingsMonth: Math.round(bookingsMonth),
        noShowBookings,
        noShowLoss,
        noShowMarginLoss,
        cancellationBookings,
        lateCancel,
        lateCancelLoss,
        manualHours,
        adminHourlyRate,
        adminBookingCost,
        afterHoursBookings,
        afterHoursLoss,
        reminderSavings,
        totalSlotsMonth: Math.round(totalSlotsMonth),
        loadPercent,
        unusedSlots: Math.round(unusedSlots),
        unusedCapacityValue,
        customerLTV,
        avgVisitsPerYear,
        lostCustomerValue,
        rentPerBooking,
        rentPercentOfCheck,
        rentLossFromUnused,
        totalDirectLoss,
        totalOperationalCost,
        totalOpportunityCost,
        totalLoss,
        totalLossYear,
        monthlyRevenue: Math.round(monthlyRevenue),
        monthlyProfit,
        lossPercent,
      },
    };

    // Update UI
    updateResults(auditData);

    // Show results section
    resultsSection.style.display = "block";

    // Scroll to results
    setTimeout(() => {
      const top = resultsSection.getBoundingClientRect().top + window.scrollY - 80;
      window.scrollTo({ top, behavior: prefersReducedMotion ? "auto" : "smooth" });

      // Trigger reveal animations
      resultsSection.querySelectorAll("[data-reveal]").forEach((el) => {
        el.classList.add("is-visible");
      });
    }, 100);
  }

  function updateResults(data) {
    const m = data.metrics;

    // Update niche label
    document.getElementById("resultsNiche").textContent = "Ваш бизнес: " + data.niche;

    // Update summary
    animateNumber(document.getElementById("totalLoss"), m.totalLoss, " ₽");
    document.getElementById("totalLossYear").textContent = formatNumber(m.totalLossYear) + " ₽";

    // Update metric cards
    updateMetricCard("metricNoShow", m.noShowLoss, " ₽", getStatus(m.noShowLoss, 50000, 20000));
    updateMetricCard("metricManual", m.manualHours, " ч", getStatus(m.manualHours, 20, 10));
    updateMetricCard("metricAfterHours", m.afterHoursLoss, " ₽", getStatus(m.afterHoursLoss, 30000, 15000));
    updateMetricCard("metricReminder", m.reminderSavings, " ₽", "good");
    updateMetricCard("metricLoad", m.loadPercent, "%", getLoadStatus(m.loadPercent));
    updateMetricCard("metricAdminCost", m.adminBookingCost, " ₽", getStatus(m.adminBookingCost, 8000, 4000));

    // Generate recommendations
    generateRecommendations(data);
  }

  function updateMetricCard(cardId, value, suffix, status) {
    const card = document.getElementById(cardId);
    if (!card) return;

    card.setAttribute("data-status", status);
    const valueEl = card.querySelector(".metric-value");
    if (valueEl) {
      animateNumber(valueEl, value, suffix);
    }
  }

  function getStatus(value, criticalThreshold, warningThreshold) {
    if (value >= criticalThreshold) return "critical";
    if (value >= warningThreshold) return "warning";
    return "good";
  }

  function getLoadStatus(percent) {
    if (percent < 50) return "critical";
    if (percent < 70) return "warning";
    return "good";
  }

  function animateNumber(el, target, suffix = "") {
    if (!el || prefersReducedMotion) {
      if (el) el.textContent = formatNumber(target) + suffix;
      return;
    }

    const duration = 1200;
    const start = 0;
    const t0 = performance.now();

    function frame(now) {
      const p = Math.min((now - t0) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      const val = Math.round(start + (target - start) * eased);
      el.textContent = formatNumber(val) + suffix;
      if (p < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function formatNumber(num) {
    return num.toLocaleString("ru-RU");
  }

  /**
   * Консервативный ориентир возврата ₽/мес — одна формула для классического и премиум PDF.
   * Составляющие: неявки, ручная запись, упущенное вне часов, аренда простаивающих слотов.
   */
  function computeConservativeReturnPotential(m) {
    return Math.round(
      m.noShowLoss * 0.5 +
        m.adminBookingCost * 0.7 +
        m.afterHoursLoss * 0.8 +
        (m.rentLossFromUnused || 0) * 0.3
    );
  }

  /** Доля ориентира возврата от суммы потерь на титуле (0–100%). */
  function computePotentialShareOfLossPercent(totalPotential, totalLoss) {
    return totalLoss > 0 ? Math.min(100, Math.round((totalPotential / totalLoss) * 100)) : 0;
  }

  // —— Recommendations ——
  const recommendationTemplates = {
    highNoShow: {
      title: "Высокий процент неявок",
      text: "Напоминания за час до визита снижают неявки на 60%. Настройте автоматические SMS или сообщения в мессенджер.",
      isGeneral: false,
    },
    manualWork: {
      title: "Много ручной работы",
      text: "Автоматизация записи экономит {hours} часов в месяц. Рассмотрите CRM или бот для записи.",
      isGeneral: true,
    },
    noOnline: {
      title: "Нет онлайн-записи",
      text: "Часть обращений приходится на время, когда админ или телефон недоступны (вечер, выходные). Онлайн-запись принимает заявки 24/7.",
      isGeneral: true,
    },
    lowLoad: {
      title: "Низкая загрузка мастеров",
      text: "При загрузке {load}% есть резерв для роста. Снизьте барьер записи — многим проще написать, чем звонить.",
      isGeneral: true,
    },
    adminCost: {
      title: "Время админа = деньги",
      text: "Если считать 400 руб/час, ручная запись обходится в {cost} руб/месяц. Автоматизация освобождает админа для работы с клиентами.",
      isGeneral: true,
    },
    afterHours: {
      title: "Упущенные записи ночью",
      text: "Клиенты думают о записи вечером, после работы. Без онлайн-записи они уходят к конкуренту.",
      isGeneral: true,
    },
    priceTransparency: {
      title: "Прозрачность цен",
      text: "Разместите актуальный прайс на видном месте. Клиенты чаще записываются, когда понимают стоимость заранее.",
      isGeneral: true,
    },
    reviewsImportance: {
      title: "Работа с отзывами",
      text: "Просите клиентов оставить отзыв после визита. Положительные отзывы увеличивают конверсию новых клиентов на 30%.",
      isGeneral: true,
    },
    repeatBooking: {
      title: "Повторные записи",
      text: "Предлагайте записаться на следующий визит сразу после текущего. Это увеличивает LTV клиента.",
      isGeneral: true,
    },
    peakHours: {
      title: "Управление пиковой загрузкой",
      text: "Если в пятницу всё занято, а во вторник пусто — предложите скидку на непопулярное время.",
      isGeneral: true,
    },
  };

  function generateRecommendations(data) {
    const grid = document.getElementById("recommendationsGrid");
    if (!grid) return;

    grid.innerHTML = "";
    grid.classList.remove("recommendations-grid--pair-last-row");
    const m = data.metrics;

    // High no-show
    if (data.noShowPercent >= 10) {
      addRecommendation(grid, recommendationTemplates.highNoShow);
    }

    // Manual work
    if (m.manualHours >= 10) {
      addRecommendation(grid, {
        ...recommendationTemplates.manualWork,
        text: recommendationTemplates.manualWork.text.replace("{hours}", m.manualHours),
      });
    }

    // No online booking
    if (!data.hasOnline) {
      addRecommendation(grid, recommendationTemplates.noOnline);
    }

    // Low load
    if (m.loadPercent < 70) {
      addRecommendation(grid, {
        ...recommendationTemplates.lowLoad,
        text: recommendationTemplates.lowLoad.text.replace("{load}", m.loadPercent),
      });
    }

    // Admin cost
    if (m.adminBookingCost >= 4000) {
      addRecommendation(grid, {
        ...recommendationTemplates.adminCost,
        text: recommendationTemplates.adminCost.text.replace("{cost}", formatNumber(m.adminBookingCost)),
      });
    }

    // After hours (if no online booking)
    if (!data.hasOnline && m.afterHoursLoss >= 10000) {
      addRecommendation(grid, recommendationTemplates.afterHours);
    }

    // Always add some general recommendations
    addRecommendation(grid, recommendationTemplates.priceTransparency);
    addRecommendation(grid, recommendationTemplates.reviewsImportance);

    if (m.loadPercent > 80) {
      addRecommendation(grid, recommendationTemplates.peakHours);
    }

    addRecommendation(grid, recommendationTemplates.repeatBooking);

    addRecommendation(grid, {
      title: "Система вместо разрозненных инструментов",
      text:
        "запИИсь объединяет онлайн-запись, напоминания и загрузку в одном сервисе (Telegram, VK, MAX). С этим PDF на руках разбор внедрения обычно занимает 10–15 минут — напишите в Telegram со словом «аудит».",
      isGeneral: true,
    });

    const recCount = grid.children.length;
    if (recCount === 7) {
      grid.lastElementChild?.classList.add("recommendation-card--full");
    }
    if (recCount === 2 || recCount === 5 || recCount === 8) {
      grid.classList.add("recommendations-grid--pair-last-row");
    }
  }

  function addRecommendation(container, rec) {
    const card = document.createElement("div");
    card.className = "recommendation-card";
    card.innerHTML = `
      <h4>${rec.title}</h4>
      <p>${rec.text}</p>
    `;
    container.appendChild(card);
  }

  // —— PDF Generation ——
  let usePremiumPdf = false;

  // Industry benchmarks by niche
  const benchmarks = {
    beauty: { noShowRate: 8, loadRate: 75, avgBookingTime: 3, name: "Салон красоты" },
    barbershop: { noShowRate: 10, loadRate: 70, avgBookingTime: 2, name: "Барбершоп" },
    clinic: { noShowRate: 5, loadRate: 80, avgBookingTime: 5, name: "Клиника / Стоматология" },
    auto: { noShowRate: 7, loadRate: 65, avgBookingTime: 4, name: "Автосервис" },
    fitness: { noShowRate: 12, loadRate: 60, avgBookingTime: 2, name: "Фитнес / Йога" },
    education: { noShowRate: 6, loadRate: 70, avgBookingTime: 3, name: "Репетиторы / Курсы" },
    vet: { noShowRate: 9, loadRate: 72, avgBookingTime: 4, name: "Ветеринария" },
    psychology: { noShowRate: 12, loadRate: 68, avgBookingTime: 5, name: "Психология / психотерапия" },
    massage: { noShowRate: 10, loadRate: 65, avgBookingTime: 3, name: "Массаж / СПА" },
    nails: { noShowRate: 9, loadRate: 78, avgBookingTime: 2, name: "Маникюр / педикюр" },
    lashes_brows: { noShowRate: 10, loadRate: 76, avgBookingTime: 2, name: "Брови / ресницы / PMU" },
    cosmetology: { noShowRate: 8, loadRate: 78, avgBookingTime: 4, name: "Косметолог (кабинет)" },
    photo: { noShowRate: 8, loadRate: 55, avgBookingTime: 5, name: "Фото / фотостудия" },
    tattoo: { noShowRate: 12, loadRate: 62, avgBookingTime: 4, name: "Тату / пирсинг" },
    grooming: { noShowRate: 10, loadRate: 72, avgBookingTime: 3, name: "Зоосалон / груминг" },
    law: { noShowRate: 6, loadRate: 72, avgBookingTime: 6, name: "Юридические консультации" },
    accounting: { noShowRate: 5, loadRate: 75, avgBookingTime: 5, name: "Бухгалтер / финансы для бизнеса" },
    optics: { noShowRate: 7, loadRate: 70, avgBookingTime: 5, name: "Оптика (подбор / приём)" },
    cleaning: { noShowRate: 10, loadRate: 66, avgBookingTime: 4, name: "Клининг" },
    repair: { noShowRate: 11, loadRate: 63, avgBookingTime: 4, name: "Ремонт техники / мастер на час" },
    other: { noShowRate: 8, loadRate: 70, avgBookingTime: 3, name: "Сфера услуг" },
  };

  function generatePdf() {
    if (!auditData) {
      alert("Сначала заполните форму и рассчитайте потери");
      return;
    }

    const { jsPDF } = window.jspdf;
    if (!jsPDF) {
      alert("Ошибка загрузки PDF библиотеки. Попробуйте обновить страницу.");
      return;
    }

    // Check for Roboto font
    if (typeof robotoBase64 === "undefined") {
      alert("Шрифт не загружен. Попробуйте обновить страницу.");
      return;
    }

    const doc = new jsPDF({
      orientation: "portrait",
      unit: "mm",
      format: "a4",
    });

    // Add Roboto font
    doc.addFileToVFS("Roboto-Regular.ttf", robotoBase64);
    doc.addFont("Roboto-Regular.ttf", "Roboto", "normal");
    doc.setFont("Roboto", "normal");

    const m = auditData.metrics;
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const margin = 18;
    const contentWidth = pageWidth - margin * 2;
    let y = 20;
    let pageNum = 1;

    const benchmark = benchmarks[auditData.nicheId] || benchmarks.other;

    // Colors (теплая палитра под печать и бренд)
    const gold = [168, 128, 72];
    const goldDark = [142, 108, 58];
    const goldLight = [220, 200, 165];
    const darkText = [38, 34, 30];
    const mutedText = [105, 98, 90];
    const white = [255, 255, 255];
    const critical = [210, 65, 58];
    const warning = [230, 145, 35];
    const good = [46, 160, 95];
    const pageBg = [252, 249, 244];
    const bgLight = [255, 252, 247];
    const bgMedium = [241, 236, 228];
    const cardCream = [255, 253, 248];
    const cardShadow = [218, 212, 204];
    const telegramBlue = [34, 158, 218];

    // Helper functions
    function applyPageDecor() {
      setFill(pageBg);
      doc.rect(0, 0, pageWidth, pageHeight, "F");
      setFill(gold);
      doc.rect(0, 0, pageWidth, 3, "F");
    }

    function addPage() {
      doc.addPage();
      pageNum++;
      y = 20;
      applyPageDecor();
    }

    function checkPageBreak(needed) {
      if (y + needed > pageHeight - 25) {
        addPage();
      }
    }

    function setColor(color) {
      doc.setTextColor(color[0], color[1], color[2]);
    }

    function setFill(color) {
      doc.setFillColor(color[0], color[1], color[2]);
    }

    function setDraw(color) {
      doc.setDrawColor(color[0], color[1], color[2]);
    }

    function drawSectionHeader(text, compact) {
      const barH = compact ? 9 : 12;
      const titleSize = compact ? 13 : 15;
      const titleY = compact ? 6.2 : 8.5;
      const yStep = compact ? 13 : 20;
      checkPageBreak(compact ? 18 : 22);
      setFill(gold);
      doc.roundedRect(margin, y, 4, barH, 1.2, 1.2, "F");
      doc.setFontSize(titleSize);
      setColor(darkText);
      doc.text(text, margin + 9, y + titleY);
      y += yStep;
    }

    function drawBrandLogo(centerX, yBaseline, size) {
      doc.setFontSize(size);
      const left = "зап";
      const mid = "ИИ";
      const right = "сь";
      const w1 = doc.getTextWidth(left);
      const w2 = doc.getTextWidth(mid);
      const w3 = doc.getTextWidth(right);
      let x = centerX - (w1 + w2 + w3) / 2;
      setColor(goldDark);
      doc.text(left, x, yBaseline);
      x += w1;
      setColor(gold);
      doc.text(mid, x, yBaseline);
      x += w2;
      setColor(goldDark);
      doc.text(right, x, yBaseline);
    }

    function drawSubHeader(text, compact) {
      checkPageBreak(compact ? 10 : 12);
      doc.setFontSize(compact ? 11 : 12);
      setColor(gold);
      doc.text(text, margin, y);
      y += compact ? 5.5 : 8;
    }

    function drawText(text, indent = 0, style = "normal") {
      checkPageBreak(6);
      doc.setFontSize(10);

      if (style === "bold") {
        setColor(darkText);
      } else if (style === "muted") {
        setColor(mutedText);
      } else {
        setColor(darkText);
      }

      const lines = doc.splitTextToSize(text, contentWidth - indent);
      lines.forEach((line) => {
        doc.text(line, margin + indent, y);
        y += 5;
      });
    }

    function drawBullet(text, indent = 0) {
      checkPageBreak(6);
      doc.setFontSize(10);
      setColor(darkText);
      doc.text("•", margin + indent, y);
      const lines = doc.splitTextToSize(text, contentWidth - indent - 5);
      lines.forEach((line, i) => {
        doc.text(line, margin + indent + 5, y);
        y += 5;
      });
    }

    function drawMetricCard(label, value, status, description) {
      checkPageBreak(28);

      const cardWidth = (contentWidth - 6) / 2;
      const cardHeight = 24;
      const cardX = margin;

      // Card background
      setFill(bgLight);
      doc.roundedRect(cardX, y, cardWidth, cardHeight, 2, 2, "F");

      // Status bar at top
      if (status === "critical") setFill(critical);
      else if (status === "warning") setFill(warning);
      else setFill(good);
      doc.rect(cardX, y, cardWidth, 3, "F");

      // Label
      doc.setFontSize(9);
      setColor(mutedText);
      doc.text(label, cardX + 4, y + 9);

      // Value
      doc.setFontSize(14);
      if (status === "critical") setColor(critical);
      else if (status === "warning") setColor(warning);
      else setColor(good);
      doc.text(value, cardX + 4, y + 17);

      // Description
      doc.setFontSize(7);
      setColor(mutedText);
      doc.text(description, cardX + 4, y + 22);
    }

    function drawMetricCardRight(label, value, status, description) {
      const cardWidth = (contentWidth - 6) / 2;
      const cardHeight = 24;
      const cardX = margin + cardWidth + 6;

      setFill(bgLight);
      doc.roundedRect(cardX, y, cardWidth, cardHeight, 2, 2, "F");

      if (status === "critical") setFill(critical);
      else if (status === "warning") setFill(warning);
      else setFill(good);
      doc.rect(cardX, y, cardWidth, 3, "F");

      doc.setFontSize(9);
      setColor(mutedText);
      doc.text(label, cardX + 4, y + 9);

      doc.setFontSize(14);
      if (status === "critical") setColor(critical);
      else if (status === "warning") setColor(warning);
      else setColor(good);
      doc.text(value, cardX + 4, y + 17);

      doc.setFontSize(7);
      setColor(mutedText);
      doc.text(description, cardX + 4, y + 22);

      y += 28;
    }

    function drawProgressBar(label, current, benchmark, max, isLowerBetter = false, compact) {
      checkPageBreak(compact ? 17 : 22);

      doc.setFontSize(compact ? 9 : 10);
      setColor(darkText);
      doc.text(label, margin, y);
      y += compact ? 4.5 : 6;

      const barWidth = contentWidth - 50;
      const barHeight = compact ? 5.5 : 8;

      // Background
      setFill(bgMedium);
      doc.roundedRect(margin, y, barWidth, barHeight, 2, 2, "F");

      // Current value bar
      const currentWidth = Math.min((current / max) * barWidth, barWidth);
      const isGood = isLowerBetter ? current <= benchmark : current >= benchmark;
      setFill(isGood ? good : critical);
      doc.roundedRect(margin, y, currentWidth, barHeight, 2, 2, "F");

      // Benchmark marker
      const benchmarkX = margin + (benchmark / max) * barWidth;
      setDraw(darkText);
      doc.setLineWidth(compact ? 1.2 : 1.5);
      doc.line(benchmarkX, y - 1.5, benchmarkX, y + barHeight + 1.5);

      // Values on the right
      doc.setFontSize(compact ? 9 : 10);
      setColor(isGood ? good : critical);
      doc.text(current + "%", margin + barWidth + 5, y + (compact ? 4.2 : 6));

      y += compact ? 9 : 12;

      doc.setFontSize(compact ? 7 : 8);
      setColor(mutedText);
      doc.text("Бенчмарк: " + benchmark + "%", margin, y);
      y += compact ? 4 : 6;
    }

    function drawInfoBox(title, items, accentColor, compact) {
      const titleY = compact ? 4.8 : 6;
      const firstBulletY = compact ? 8.5 : 12;
      const lineStep = compact ? 3.65 : 5;
      const itemFont = compact ? 8 : 9;
      const afterGap = compact ? 2.5 : 5;
      const maxTextW = contentWidth - 12;

      doc.setFontSize(itemFont);
      setColor(darkText);
      let totalLines = 0;
      const wrappedItems = items.map((item) => {
        const lines = doc.splitTextToSize("• " + item, maxTextW);
        totalLines += lines.length;
        return lines;
      });

      const boxHeight = (compact ? firstBulletY : 8) + totalLines * lineStep + (compact ? 2 : 6);
      checkPageBreak(boxHeight + afterGap + 2);

      setFill(bgLight);
      doc.roundedRect(margin, y, contentWidth, boxHeight, 2, 2, "F");

      setFill(accentColor);
      doc.rect(margin, y, 3, boxHeight, "F");

      doc.setFontSize(compact ? 9 : 10);
      setColor(accentColor);
      doc.text(title, margin + 6, y + titleY);

      doc.setFontSize(itemFont);
      setColor(darkText);
      let yy = y + firstBulletY;
      wrappedItems.forEach((lines) => {
        lines.forEach((line) => {
          doc.text(line, margin + 6, yy);
          yy += lineStep;
        });
      });

      y += boxHeight + afterGap;
    }

    // ========== PAGE 1: COVER ==========
    applyPageDecor();
    y = 24;

    drawBrandLogo(pageWidth / 2, y, 24);
    y += 8;

    doc.setFontSize(9);
    setColor(mutedText);
    doc.text("zapiis.ru", pageWidth / 2, y, { align: "center" });
    y += 11;

    // Main title
    doc.setFontSize(22);
    setColor(darkText);
    doc.text("АУДИТ ЗАПИСИ", pageWidth / 2, y, { align: "center" });
    y += 7;

    doc.setFontSize(11);
    setColor(mutedText);
    const coverSubtitleLines = doc.splitTextToSize(
      "Персональный разбор: где утекает выручка и что с этим сделать",
      contentWidth - 4
    );
    coverSubtitleLines.forEach((ln, i) => {
      doc.text(ln, pageWidth / 2, y + i * 4.8, { align: "center" });
    });
    y += coverSubtitleLines.length * 4.8 + 9;

    // Business info card
    setFill(bgLight);
    doc.roundedRect(margin, y, contentWidth, 45, 4, 4, "F");
    setDraw(goldLight);
    doc.setLineWidth(0.35);
    doc.roundedRect(margin, y, contentWidth, 45, 4, 4, "S");
    setDraw(gold);
    doc.setLineWidth(0.65);
    doc.roundedRect(margin + 1.2, y + 1.2, contentWidth - 2.4, 45 - 2.4, 3, 3, "S");

    doc.setFontSize(11);
    setColor(gold);
    doc.text("ПРОФИЛЬ БИЗНЕСА", margin + 6, y + 10);

    doc.setFontSize(10);
    setColor(darkText);
    doc.text("Ниша: " + benchmark.name, margin + 6, y + 20);
    doc.text("Специалистов: " + auditData.masters, margin + 6, y + 27);
    doc.text("Записей в день: " + auditData.bookingsDay, margin + 6, y + 34);
    doc.text("Режим: " + auditData.workHours + " ч/день, " + auditData.workDays + " дн/нед", margin + 6, y + 41);

    doc.text("Средний чек: " + formatNumber(auditData.avgCheck) + " ₽", margin + 90, y + 20);
    doc.text("Город: " + auditData.city, margin + 90, y + 27);
    doc.text("Маржа: " + auditData.avgMargin + "%", margin + 90, y + 34);
    doc.text("Повторные клиенты: " + auditData.repeatRate + "%", margin + 90, y + 41);

    y += 55;

    // Main loss card
    setFill(cardShadow);
    doc.roundedRect(margin + 0.5, y + 0.5, contentWidth, 40, 4, 4, "F");
    setFill(critical);
    doc.roundedRect(margin, y, contentWidth, 40, 4, 4, "F");

    doc.setFontSize(11);
    setColor(white);
    doc.text("ЕЖЕМЕСЯЧНЫЕ ПОТЕРИ", pageWidth / 2, y + 12, { align: "center" });

    doc.setFontSize(32);
    doc.text(formatNumber(m.totalLoss) + " ₽", pageWidth / 2, y + 30, { align: "center" });

    y += 48;

    // Annual projection
    setFill(bgMedium);
    doc.roundedRect(margin, y, contentWidth, 18, 2, 2, "F");

    doc.setFontSize(10);
    setColor(mutedText);
    doc.text("Потери за год:", margin + 6, y + 11);

    doc.setFontSize(14);
    setColor(critical);
    doc.text(formatNumber(m.totalLossYear) + " ₽", margin + 55, y + 11);

    doc.setFontSize(10);
    setColor(mutedText);
    doc.text("Доля от выручки: " + m.lossPercent + "%", margin + 110, y + 11);

    y += 26;

    doc.setFontSize(9.5);
    setColor(mutedText);
    const coverBridge = doc.splitTextToSize(
      "Каждый месяц без изменений повторяет эту картину. Ниже — откуда берутся цифры, что улучшить в первую очередь и как ускорить внедрение (в конце отчёта — ориентир возврата и контакты команды запИИсь).",
      contentWidth
    );
    coverBridge.forEach((line) => {
      doc.text(line, margin, y);
      y += 4.8;
    });
    y += 6;

    // Quick summary points
    drawSectionHeader("Где вы теряете деньги сейчас");

    const problems = [];
    if (auditData.noShowPercent > benchmark.noShowRate) {
      problems.push("Неявки (" + auditData.noShowPercent + "%) выше бенчмарка (" + benchmark.noShowRate + "%)");
    }
    if (m.loadPercent < benchmark.loadRate) {
      problems.push("Загрузка (" + m.loadPercent + "%) ниже оптимума (" + benchmark.loadRate + "%)");
    }
    if (!auditData.hasOnline) {
      problems.push("Нет онлайн-записи — теряете клиентов в нерабочее время");
    }
    if (!auditData.hasReminders) {
      problems.push("Нет напоминаний — повышенный процент неявок");
    }
    if (m.manualHours > 15) {
      problems.push("Админ тратит " + m.manualHours + "+ ч/мес на ручную запись");
    }

    if (problems.length === 0) {
      problems.push("Показатели в пределах нормы для вашей ниши");
    }

    problems.forEach((p, i) => {
      drawBullet(p);
    });

    // ========== PAGE 2: DETAILED METRICS ==========
    addPage();

    drawSectionHeader("Детальный анализ метрик", true);

    // Metric cards row 1 (компактная сетка — умещается с бенчмарками и выводами на одной странице)
    function drawMetricBox(x, width, title, mainValue, mainUnit, details, status) {
      const boxHeight = 29;

      // Background
      setFill(bgLight);
      doc.roundedRect(x, y, width, boxHeight, 2.5, 2.5, "F");

      // Status indicator
      if (status === "critical") setFill(critical);
      else if (status === "warning") setFill(warning);
      else setFill(good);
      doc.roundedRect(x, y, width, 2.8, 2.5, 2.5, "F");
      doc.rect(x, y + 1.2, width, 1.6, "F");

      // Title
      doc.setFontSize(8);
      setColor(mutedText);
      doc.text(title, x + 4, y + 9);

      // Main value (одна строка; при длинном тексте уменьшаем шрифт)
      if (status === "critical") setColor(critical);
      else if (status === "warning") setColor(warning);
      else setColor(good);
      const valueStr = mainValue + mainUnit;
      let valueSize = 14;
      for (; valueSize >= 11; valueSize--) {
        doc.setFontSize(valueSize);
        if (doc.getTextWidth(valueStr) <= width - 10) break;
      }
      doc.text(valueStr, x + 4, y + 18);

      // Details
      doc.setFontSize(6.5);
      setColor(mutedText);
      const detLines = doc.splitTextToSize(details, width - 8);
      doc.text(detLines[0] || "", x + 4, y + 25.5);

      return boxHeight;
    }

    const halfWidth = (contentWidth - 6) / 2;
    const thirdWidth = (contentWidth - 12) / 3;

    // Row 1: No-show & Load
    const noShowStatus = auditData.noShowPercent > benchmark.noShowRate + 5 ? "critical" :
                         auditData.noShowPercent > benchmark.noShowRate ? "warning" : "good";
    drawMetricBox(margin, halfWidth, "НЕЯВКИ (NO-SHOW)",
      auditData.noShowPercent, "%",
      "Бенчмарк: " + benchmark.noShowRate + "% | Потери: " + formatNumber(m.noShowMarginLoss) + " ₽",
      noShowStatus);

    const loadStatus = m.loadPercent < 50 ? "critical" : m.loadPercent < benchmark.loadRate ? "warning" : "good";
    drawMetricBox(margin + halfWidth + 6, halfWidth, "ЗАГРУЗКА МАСТЕРОВ",
      m.loadPercent, "%",
      "Бенчмарк: " + benchmark.loadRate + "% | Свободно: " + m.unusedSlots + " слотов",
      loadStatus);

    y += 32;

    // Row 2: Manual work & After-hours
    const manualStatus = m.manualHours > 20 ? "critical" : m.manualHours > 10 ? "warning" : "good";
    drawMetricBox(margin, halfWidth, "РУЧНАЯ ЗАПИСЬ",
      m.manualHours, " ч/мес",
      auditData.manualPercent + "% записей | Стоимость: " + formatNumber(m.adminBookingCost) + " ₽",
      manualStatus);

    const afterHoursStatus = !auditData.hasOnline ? "critical" : "good";
    drawMetricBox(margin + halfWidth + 6, halfWidth, "УПУЩЕНО В НЕРАБОЧЕЕ ВРЕМЯ",
      formatNumber(m.afterHoursLoss), " ₽",
      auditData.hasOnline ? "Онлайн-запись есть" : "~" + m.afterHoursBookings + " записей упущено",
      afterHoursStatus);

    y += 32;

    // Row 3: LTV & Cancellations
    drawMetricBox(margin, halfWidth, "LTV КЛИЕНТА",
      formatNumber(m.customerLTV), " ₽",
      "Повторных: " + auditData.repeatRate + "% | ~" + m.avgVisitsPerYear + " визитов/год",
      "good");

    const cancelStatus = m.lateCancelLoss > 20000 ? "critical" : m.lateCancelLoss > 10000 ? "warning" : "good";
    drawMetricBox(margin + halfWidth + 6, halfWidth, "ПОЗДНИЕ ОТМЕНЫ",
      formatNumber(m.lateCancelLoss), " ₽/мес",
      "~" + m.lateCancel + " отмен без возможности заполнить",
      cancelStatus);

    y += 33;

    // Progress bars section
    drawSubHeader("Сравнение с бенчмарками отрасли", true);

    drawProgressBar("Процент неявок (меньше = лучше)", auditData.noShowPercent, benchmark.noShowRate, 30, true, true);
    drawProgressBar("Загрузка расписания (больше = лучше)", m.loadPercent, benchmark.loadRate, 100, false, true);

    y += 2;

    // Key insights
    drawSubHeader("Ключевые выводы", true);

    const daysPerMonth = (auditData.workDays / 7) * 30;
    const monthlyBookings = auditData.bookingsDay * daysPerMonth;

    if (auditData.noShowPercent > benchmark.noShowRate) {
      const excessRate = auditData.noShowPercent - benchmark.noShowRate;
      const excessLoss = Math.round(monthlyBookings * (excessRate / 100) * auditData.avgCheck);
      drawBullet("Неявки выше бенчмарка на " + excessRate + "% = сверхпотери " + formatNumber(excessLoss) + " ₽/мес");
    }

    if (m.loadPercent < benchmark.loadRate) {
      drawBullet("Загрузка ниже нормы — потенциал роста " + formatNumber(m.unusedCapacityValue) + " ₽/мес");
    }

    if (!auditData.hasReminders) {
      drawBullet("Без напоминаний неявки можно снизить на 40-60%");
    }

    drawBullet("При потере клиента вы теряете " + formatNumber(m.customerLTV) + " ₽ будущего дохода");


    y += 4;
    drawText(
      "Цифры основаны на ваших вводных и отраслевых ориентирах — их можно перепроверить повторным расчётом через 30 дней после изменений.",
      0,
      "muted"
    );
    drawText(
      "Дальше — конкретные действия: онлайн-запись, напоминания и единый календарь закрывают большую часть разрывов из отчёта.",
      0,
      "normal"
    );

    // ========== PAGE 3: RECOMMENDATIONS (всё на одной странице, без повторов про продукт) ==========
    addPage();

    drawSectionHeader("Рекомендации по исправлению", true);

    let recNum = 1;

    // No-show recommendations
    if (auditData.noShowPercent >= 8) {
      drawInfoBox(
        recNum + ". Снизить неявки",
        [
          "ПРОБЛЕМА: Неявки " + auditData.noShowPercent + "% = " + formatNumber(m.noShowLoss) + " ₽/мес потерь",
          "Отправлять напоминание за 24 часа до визита",
          "Повторное напоминание за 1-2 часа",
          "Просить подтверждение (ответное сообщение)",
          "Ввести депозит для дорогих услуг",
          "РЕЗУЛЬТАТ: -40-60% неявок = +" + formatNumber(Math.round(m.noShowLoss * 0.5)) + " ₽/мес",
        ],
        critical
      );
      recNum++;
    }

    // Manual work recommendations
    if (m.manualHours >= 8) {
      drawInfoBox(
        recNum + ". Автоматизировать запись",
        [
          "ПРОБЛЕМА: Админ тратит " + m.manualHours + " ч/мес на ручную запись",
          "Внедрить онлайн-запись (сайт, соцсети, мессенджеры)",
          "Использовать ПО с синхронизацией календаря",
          "Включить самостоятельный перенос записи клиентом",
          "РЕЗУЛЬТАТ: -70-80% времени = " + Math.round(m.manualHours * 0.75) + " ч/мес свободно",
        ],
        warning
      );
      recNum++;
    }

    // Online booking
    if (!auditData.hasOnline) {
      drawInfoBox(
        recNum + ". Включить запись 24/7",
        [
          "ПРОБЛЕМА: Нет онлайн-записи = " + formatNumber(m.afterHoursLoss) + " ₽/мес упущено",
          "Добавить виджет записи на сайт",
          "Подключить запись в Telegram/WhatsApp/VK",
          "Показывать свободные слоты в реальном времени",
          "РЕЗУЛЬТАТ: ориентир +" + auditData.afterHoursPercent + "% обращений вне смены = до +" + formatNumber(m.afterHoursLoss) + " ₽/мес",
        ],
        warning
      );
      recNum++;
    }

    // Utilization
    if (m.loadPercent < 65) {
      drawInfoBox(
        recNum + ". Повысить загрузку",
        [
          "ПРОБЛЕМА: Загрузка " + m.loadPercent + "% — много простоя",
          "Скидки в непопулярные часы (10-20%)",
          "Пакетные предложения на «мёртвые» дни",
          "Запустить реферальную программу",
          "Улучшить видимость (Google Maps, соцсети)",
          "РЕЗУЛЬТАТ: +10-15% загрузки = +" + formatNumber(m.unusedCapacityValue) + " ₽/мес"
        ],
        warning
      );
      recNum++;
    }

    // General recommendations
    drawInfoBox(
      recNum + ". Общие практики",
      [
        "Показывать цены открыто на всех каналах",
        "Просить отзывы после каждого визита (цель: 4.5+ рейтинг)",
        "Предлагать записаться на следующий визит до ухода",
        "Отслеживать паттерны записей еженедельно",
        "Отвечать на запросы в течение 15 минут в рабочие часы",
        "Единый сценарий записи на всех каналах — меньше путаницы у клиента и у админа",
      ],
      good
    );

    drawSubHeader("Почему имеет смысл обсудить запИИсь", true);
    drawText(
      "Сервис запИИсь закрывает типовые разрывы из отчёта (неявки, ночные заявки, ручная переписка) в одной связке: запись 24/7, напоминания, календарь. Разбор по этому PDF — около 15 минут, без обязательств.",
      0,
      "muted"
    );
    y += 2;

    // ========== PAGE 4: ACTION PLAN (только 4 карточки недель на всю страницу) ==========
    addPage();

    drawSectionHeader("30-дневный план действий", true);

    function takeThreeTasks(primary, secondary) {
      const seen = new Set();
      const out = [];
      function add(list) {
        for (const item of list) {
          if (!item || seen.has(item)) continue;
          seen.add(item);
          out.push(item);
          if (out.length >= 3) return;
        }
      }
      add(primary);
      if (out.length < 3) add(secondary);
      const pad = [
        "Закрепить ответственного за показатели записи и напоминания",
        "Раз в неделю сверять календарь с фактической занятостью",
        "Через 30 дней ввести те же цифры в калькулятор и сравнить динамику",
      ];
      if (out.length < 3) add(pad);
      return out.slice(0, 3);
    }

    function buildActionPlanWeeks() {
      const d = auditData;
      const mk = d.metrics;
      const b = benchmark;

      const w1 = [];
      if (!d.hasReminders) {
        w1.push("Включить напоминания за 24 ч до визита (мессенджер или SMS)");
      } else if (d.noShowPercent > b.noShowRate) {
        w1.push("Усилить цепочку: второе напоминание за 1–2 ч + просьба ответить «Ок»");
      }
      if (d.noShowPercent >= b.noShowRate) {
        w1.push("Озвучить клиентам политику неявок и отмен (короткий текст при записи)");
      }
      if (!d.hasOnline) {
        w1.push("Вынести ссылку или бота записи в шапку профиля и актуальное описание");
      }
      if (d.manualPercent >= 50) {
        w1.push("Зафиксировать скрипт телефонной записи для администратора");
      }
      if (d.cancellationPercent >= 10) {
        w1.push("Прописать срок бесплатной отмены и сообщить его при записи");
      }
      const nicheQuick = {
        clinic: "В напоминании: адрес кабинета и подготовка к приёму",
        beauty: "Сверить длительность услуг в прайсе и в расписании",
        barbershop: "Обновить услуги и длительность в соцсетях и у администратора",
        auto: "В первом контакте — ориентир по срокам и необходимости диагностики",
        fitness: "Напоминание: форма, вода, правила опоздания",
        education: "Напоминание с темой занятия и каналом связи",
        vet: "Напоминание: голодная диета / переносы при вакцинации — коротко в SMS",
        psychology: "За сутки: подтвердить формат (онлайн/офлайн) и ссылку на встречу",
        massage: "Уточнить противопоказания и время прибытия за 2–3 ч",
        nails: "Напоминание с моделью/дизайном и политикой переноса записи",
        lashes_brows: "Предупредить про отказ от кофеина/алкоголя, если уместно по процедуре",
        cosmetology: "Список подготовки к процедуре и контакт при реакции на препарат",
        photo: "Погода, локация, время сбора и что взять с собой — одним сообщением",
        tattoo: "Напоминание об эскизе, сне и отказе от алкоголя по правилам студии",
        grooming: "Вес питомца, стрижка «под машинку» или модель — зафиксировать в записи",
        law: "Попросить клиента приложить документы к визиту списком (паспорт, договор)",
        accounting: "Срок сдачи отчётности и перечень закрывающих — в подтверждении слота",
        optics: "Напоминание взять старые очки / рецепт для подбора линз",
        cleaning: "Адрес, домофон, наличие воды/пылесоса — в подтверждении заказа",
        repair: "Модель техники, симптомы и гарантия — в первом сообщении после записи",
      };
      if (nicheQuick[d.nicheId]) w1.push(nicheQuick[d.nicheId]);

      const w1fb = [
        "Актуализировать цены на всех каналах, где клиент выбирает услугу",
        "Проверить совпадение телефона, адреса и графика везде",
        "В рабочие часы — ответ на запрос о записи до 15 минут",
      ];
      const week1 = takeThreeTasks(w1, w1fb);

      const w2 = [];
      if (!d.hasOnline) {
        w2.push("Сравнить 2–3 варианта онлайн-записи: виджет, бот, модуль CRM");
      }
      w2.push("Скрипт подтверждения: дата, время, специалист, правила отмены");
      w2.push("Заполнить Google Бизнес-профиль: часы, фото, услуги, ссылка на запись");
      if (mk.manualHours >= 8) {
        w2.push("Свести календари всех " + d.masters + " специалистов в одну систему");
      }
      if (mk.loadPercent < b.loadRate) {
        w2.push("Выгрузить простои: какие дни недели слабее всего (загрузка " + mk.loadPercent + "%)");
      }
      if (mk.rentPercentOfCheck >= 22) {
        w2.push("Доля аренды в чеке " + mk.rentPercentOfCheck + "% — приоритет: заполнить слоты");
      }
      const w2fb = [
        "Шаблоны ответов в мессенджерах на типовые вопросы о записи",
        "Короткий FAQ: как записаться, перенести и отменить визит",
        "Проверить реквизиты и политику на сайте и в профилях",
      ];
      const week2 = takeThreeTasks(w2, w2fb);

      const w3 = [];
      if (!d.hasOnline) {
        w3.push("Запустить запись 24/7 на выбранном канале (сайт, Telegram, VK)");
      } else {
        w3.push("Включить самостоятельный перенос слота по понятным правилам");
      }
      if (mk.loadPercent < 65) {
        w3.push("Акция или бонус на 2–3 самых слабых дня (сейчас загрузка " + mk.loadPercent + "%)");
      } else if (mk.loadPercent > 85) {
        w3.push("На пиковые услуги — предоплата или депозит против неявок");
      }
      if (mk.lateCancelLoss >= 8000) {
        w3.push("Лист ожидания на слоты от поздних отмен (потери ~" + formatNumber(mk.lateCancelLoss) + " \u20bd/мес)");
      }
      if (d.repeatRate < 52) {
        w3.push("Предлагать следующий визит при оплате (повторы сейчас " + d.repeatRate + "%)");
      }
      w3.push("Системно собирать отзывы: ссылка или QR сразу после визита");
      const w3fb = [
        "Еженедельный чек-лист: нет ли двойных записей и «дыр» в графике",
        "Обучить персонал одному сценарию переноса и отмены",
        "Закрепить прайс в профиле и закреплённых сообщениях",
      ];
      const week3 = takeThreeTasks(w3, w3fb);

      const w4 = [];
      w4.push("Неявки: сейчас " + d.noShowPercent + "%, ориентир по нише — до " + b.noShowRate + "%");
      w4.push("Ручная запись: ~" + mk.manualHours + " ч/мес — цель сократить на 25–30% за месяц");
      if (!d.hasOnline && mk.afterHoursLoss > 0) {
        w4.push("Без онлайн-записи упущено ~" + formatNumber(mk.afterHoursLoss) + " \u20bd/мес — замер после запуска");
      } else if (mk.loadPercent < b.loadRate) {
        w4.push("Загрузка " + mk.loadPercent + "% при норме " + b.loadRate + "% — отслеживать прирост по неделям");
      } else if (d.repeatRate < 55) {
        w4.push("LTV ~" + formatNumber(mk.customerLTV) + " \u20bd — растить долю повторных (сейчас " + d.repeatRate + "%)");
      } else {
        w4.push("Доля потерь от выручки " + mk.lossPercent + "% — что из блока аудита дало максимум эффекта");
      }
      const week4 = takeThreeTasks(w4, [
        "Зафиксировать решения и даты внедрения в одном документе",
        "Согласовать с командой одну метрику успеха на следующий месяц",
        "Повторить аудит с новыми цифрами через 30 дней",
      ]);

      return [
        { title: "Быстрые победы", tasks: week1 },
        { title: "Оптимизация", tasks: week2 },
        { title: "Внедрение", tasks: week3 },
        { title: "Анализ результатов", tasks: week4 },
      ];
    }

    const actionWeeks = buildActionPlanWeeks();

    const totalPotential = computeConservativeReturnPotential(m);
    const totalPotentialYear = totalPotential * 12;
    const potPct = computePotentialShareOfLossPercent(totalPotential, m.totalLoss);

    const weekPad = 3.5;
    const weekOrdinals = ["1-я", "2-я", "3-я", "4-я"];
    const weekCardGap = 3.5;
    const weekTitleFont = 11;
    const weekTitleLine = 4.6;
    const weekTaskFont = 9;
    const weekLineStep = 5.15;
    const weekBetweenGoals = 5.9;
    const weekLastGoalPad = 2.4;
    const weekCheckSize = 3.7;
    const weekCheckToText = 4.2;
    const weekTickFont = 9.5;
    const weekMinStripH = 2 * (8 + weekPad);

    function computeWeekStripLayout(title, tasks) {
      const cardX = margin;
      const cardW = contentWidth;
      const accentW = 3;
      let stripH = 2 * (12.5 + weekPad);
      let badgeR = 12.5;
      let blockLeft = cardX + accentW + weekPad * 2 + badgeR * 2 + 2;
      let titleLines = [];
      let wraps = [];
      let textLeft = blockLeft + weekCheckSize + weekCheckToText;

      for (let iter = 0; iter < 8; iter++) {
        badgeR = Math.min(12.5, Math.max(8, stripH / 2 - weekPad));
        blockLeft = cardX + accentW + weekPad * 2 + badgeR * 2 + 2;
        textLeft = blockLeft + weekCheckSize + weekCheckToText;
        const titleMaxW = cardW - (blockLeft - cardX) - weekPad;
        doc.setFontSize(weekTitleFont);
        titleLines = doc.splitTextToSize(title, titleMaxW).slice(0, 2);
        const titleH = titleLines.length * weekTitleLine;

        const textMaxW = cardX + cardW - textLeft - weekPad;
        doc.setFontSize(weekTaskFont);
        wraps = tasks.map((t) => doc.splitTextToSize(t, Math.max(24, textMaxW)));

        let bodyAfterFirstBaseline = 0;
        wraps.forEach((w, idx) => {
          const lines = Math.max(1, w.length);
          bodyAfterFirstBaseline += (lines - 1) * weekLineStep;
          if (idx < wraps.length - 1) {
            bodyAfterFirstBaseline += weekBetweenGoals;
          } else {
            bodyAfterFirstBaseline += weekLastGoalPad;
          }
        });

        const tasksYOffset = weekPad + 1 + titleH + 1.5;
        const innerBody = tasksYOffset + bodyAfterFirstBaseline + weekPad;
        const nextStripH = Math.max(weekMinStripH, innerBody);
        if (Math.abs(nextStripH - stripH) < 0.25) {
          stripH = nextStripH;
          break;
        }
        stripH = nextStripH;
      }

      return { stripH, badgeR, blockLeft, textLeft, titleLines, wraps };
    }

    function drawWeekStrip(weekIndex, layout, tasks) {
      const stripH = layout.stripH;
      const badgeR = layout.badgeR;
      const blockLeft = layout.blockLeft;
      const textLeft = layout.textLeft;
      const titleLines = layout.titleLines;
      const wraps = layout.wraps;

      const cardX = margin;
      const cardW = contentWidth;
      const cornerR = 3.5;
      const accentW = 3;
      const accentR = 1.2;

      setFill(cardShadow);
      doc.roundedRect(cardX + 0.45, y + 0.45, cardW, stripH, cornerR, cornerR, "F");
      setFill([236, 232, 225]);
      doc.roundedRect(cardX + 0.2, y + 0.2, cardW, stripH, cornerR, cornerR, "F");
      setFill(cardCream);
      doc.roundedRect(cardX, y, cardW, stripH, cornerR, cornerR, "F");
      setFill(gold);
      doc.roundedRect(cardX, y, accentW, stripH, accentR, accentR, "F");

      setDraw(goldLight);
      doc.setLineWidth(0.35);
      doc.roundedRect(cardX, y, cardW, stripH, cornerR, cornerR, "S");
      setDraw(gold);
      doc.setLineWidth(0.5);
      doc.roundedRect(cardX + 0.9, y + 0.9, cardW - 1.8, stripH - 1.8, 2.5, 2.5, "S");

      const badgeCx = cardX + accentW + weekPad + badgeR;
      const badgeCy = y + stripH / 2;
      setDraw(goldLight);
      doc.setLineWidth(0.5);
      doc.circle(badgeCx, badgeCy, badgeR, "S");
      setFill(gold);
      doc.circle(badgeCx, badgeCy, badgeR - 1, "F");
      setColor(white);
      const ord = weekOrdinals[weekIndex - 1] || String(weekIndex) + "-я";
      let ordSize = 16;
      doc.setFontSize(ordSize);
      for (; ordSize >= 11; ordSize--) {
        doc.setFontSize(ordSize);
        if (doc.getTextWidth(ord) <= badgeR * 1.9) break;
      }
      doc.text(ord, badgeCx, badgeCy - 3.4, { align: "center" });
      let wSize = 11;
      for (; wSize >= 8; wSize--) {
        doc.setFontSize(wSize);
        if (doc.getTextWidth("\u043d\u0435\u0434\u0435\u043b\u044f") <= badgeR * 2.05) break;
      }
      doc.text("\u043d\u0435\u0434\u0435\u043b\u044f", badgeCx, badgeCy + 4.5, { align: "center" });

      doc.setFontSize(weekTitleFont);
      setColor(darkText);
      let titleY = y + weekPad + 1;
      titleLines.forEach((ln) => {
        doc.text(ln, blockLeft, titleY);
        titleY += weekTitleLine;
      });

      let rowBaseline = titleY + 1.5;
      doc.setFontSize(weekTaskFont);
      setColor(mutedText);

      tasks.forEach((task, ti) => {
        const wrapped = wraps[ti];
        const bx = blockLeft;
        setFill(white);
        doc.roundedRect(bx, rowBaseline - 3.65, weekCheckSize, weekCheckSize, 0.65, 0.65, "F");
        setDraw(gold);
        doc.setLineWidth(0.3);
        doc.roundedRect(bx, rowBaseline - 3.65, weekCheckSize, weekCheckSize, 0.65, 0.65, "S");
        setColor(gold);
        doc.setFontSize(weekTickFont);
        doc.text("\u2713", bx + 0.62, rowBaseline - 0.55);
        doc.setFontSize(weekTaskFont);
        setColor(mutedText);
        let ty = rowBaseline;
        wrapped.forEach((line) => {
          doc.text(line, textLeft, ty);
          ty += weekLineStep;
        });
        const lines = Math.max(1, wrapped.length);
        rowBaseline += (lines - 1) * weekLineStep;
        if (ti < tasks.length - 1) {
          rowBaseline += weekBetweenGoals;
        } else {
          rowBaseline += weekLastGoalPad;
        }
      });

      return stripH;
    }

    for (let wi = 0; wi < 4; wi++) {
      const layout = computeWeekStripLayout(actionWeeks[wi].title, actionWeeks[wi].tasks);
      checkPageBreak(layout.stripH + weekCardGap + 2);
      const h = drawWeekStrip(wi + 1, layout, actionWeeks[wi].tasks);
      y += h + weekCardGap;
    }

    // ========== Ориентир возврата — на странице с планом недель ==========
    const gapBeforeSavings = 4;
    const savingsHeight = 56;
    checkPageBreak(gapBeforeSavings + savingsHeight + 6);
    y += gapBeforeSavings;

    setFill(cardShadow);
    doc.roundedRect(margin + 0.5, y + 0.5, contentWidth, savingsHeight, 5, 5, "F");
    setFill([255, 246, 232]);
    doc.roundedRect(margin, y, contentWidth, savingsHeight, 5, 5, "F");
    setDraw(goldLight);
    doc.setLineWidth(0.35);
    doc.roundedRect(margin, y, contentWidth, savingsHeight, 5, 5, "S");

    setFill(gold);
    doc.roundedRect(margin, y, contentWidth, 8, 5, 5, "F");
    doc.rect(margin, y + 4, contentWidth, 4, "F");

    // Title in gold bar
    doc.setFontSize(8.5);
    setColor(white);
    doc.text("КОНСЕРВАТИВНЫЙ ОРИЕНТИР ВОЗВРАТА В МЕСЯЦ (ПО ВАШИМ ДАННЫМ)", pageWidth / 2, y + 5.5, { align: "center" });

    doc.setFontSize(34);
    setColor(gold);
    doc.text(formatNumber(totalPotential) + " ₽", margin + 13, y + 30);

    doc.setFontSize(12);
    setColor(mutedText);
    doc.text("в месяц ориентировочно", margin + 13, y + 40);

    doc.setFontSize(8.5);
    setColor(mutedText);
    doc.text("до ~" + formatNumber(totalPotentialYear) + " ₽ в год при том же эффекте", margin + 13, y + 46);
    if (potPct > 0) {
      doc.text("~" + potPct + "% от суммы потерь на титуле — без завышенных коэффициентов", margin + 13, y + 51.5);
    }

    // Breakdown on the right
    const breakdownX = margin + 84;
    const breakdownValX = breakdownX + 66;
    const breakdownLine = 7.8;

    setColor(good);
    doc.setFontSize(11);
    doc.text("▲ Снижение неявок", breakdownX, y + 18);
    setColor(darkText);
    doc.setFontSize(12);
    doc.text("+" + formatNumber(Math.round(m.noShowLoss * 0.5)) + " ₽", breakdownValX, y + 18);

    setColor(good);
    doc.setFontSize(11);
    doc.text("▲ Автоматизация записи", breakdownX, y + 18 + breakdownLine);
    setColor(darkText);
    doc.setFontSize(12);
    doc.text("+" + formatNumber(Math.round(m.adminBookingCost * 0.7)) + " ₽", breakdownValX, y + 18 + breakdownLine);

    setColor(good);
    doc.setFontSize(11);
    doc.text("▲ Запись 24/7", breakdownX, y + 18 + 2 * breakdownLine);
    setColor(darkText);
    doc.setFontSize(12);
    doc.text("+" + formatNumber(Math.round(m.afterHoursLoss * 0.8)) + " ₽", breakdownValX, y + 18 + 2 * breakdownLine);

    setColor(good);
    doc.setFontSize(11);
    doc.text("▲ Оптимизация загрузки", breakdownX, y + 18 + 3 * breakdownLine);
    setColor(darkText);
    doc.setFontSize(12);
    doc.text("+" + formatNumber(Math.round((m.rentLossFromUnused || 0) * 0.3)) + " ₽", breakdownValX, y + 18 + 3 * breakdownLine);

    y += savingsHeight;

    // ========== Последняя страница: подробный промо-блок запИИсь ==========
    addPage();
    const promoTop = 10;
    y = promoTop;
    const promoInnerX = margin + 10;
    const promoTextW = contentWidth - 20;
    const prodRibbonH = 9;
    const promoBulletX = promoInnerX;
    const promoTextX = promoInnerX + 4.8;
    const promoListTextW = promoTextW - 5.5;
    const promoLineStep = 4.1;
    const stepsBlockW = promoTextW - 2;
    const stepHang = 6.5;
    const prodLogoDrop = 4;
    const promoBenefitsBullets = [
      "Онлайн-запись 24/7 в мессенджерах и на сайте — клиент выбирает слот без звонка администратору",
      "Цепочки напоминаний и ответ «Ок» — прозрачно снижают неявки и отмены в последний момент",
      "Один календарь на всех специалистов, защита от двойных броней и пересечений",
      "Сценарии под ваш бренд: тексты, правила отмены, депозиты — не «коробка», а ваши правила",
      "Наглядная загрузка и простои — проще решить, куда направить маркетинг и акции",
      "Меньше операционного шума: админ не держит в голове десятки чатов и переносов",
    ];
    const promoFromReportBullets = [
      "Разрывы по неявкам и отменам закрываются настройкой напоминаний и политики записи в одном месте.",
      "Упущенные заявки вне часов — виджет и бот принимают запись, пока вы не на линии.",
      "Ручная переписка — клиент сам переносит слот в рамках правил; админ подключается к исключениям.",
      "Низкая загрузка — видно «дыры» в расписании; проще стимулировать спрос точечно.",
    ];
    const promoSteps = [
      "1) Вы присылаете этот PDF и кратко описываете процесс записи сейчас.",
      "2) За 15–20 минут разбираем, какие настройки запИИсь закроют ваши пункты из отчёта — без обязательств.",
      "3) Если решите подключаться — настраиваем каналы, слоты, напоминания и переносы под вашу схему.",
    ];
    const promoClosingMuted =
      "Формат спокойный, без давления: решение за вами. Подключение под ваш бренд, тексты и правила отмен.";
    const btnWidth = 72;
    const btnHeight = 14;
    const btnGap = 8;
    const lossBridge =
      "По этому аудиту: оценка потерь порядка ~" +
      formatNumber(m.totalLoss) +
      " \u20BD/мес, консервативный ориентир возврата ~" +
      formatNumber(totalPotential) +
      " \u20BD/мес. При ~" +
      formatNumber(Math.round(m.bookingsMonth)) +
      " записях/мес и " +
      auditData.masters +
      " специалистах типичный эффект даёт связка из трёх вещей: меньше неявок за счёт напоминаний, меньше ручной переписки, приём заявок тогда, когда клиент готов записаться, а не только когда открыт телефон.";

    let mPy = y + prodRibbonH + 6 + 14 + prodLogoDrop + 6.5 + 6;
    doc.splitTextToSize(lossBridge, promoTextW).forEach(() => {
      mPy += 4.35;
    });
    mPy += 3 + 5;
    let mFy = mPy;
    promoBenefitsBullets.forEach((body) => {
      mFy += doc.splitTextToSize(body, promoListTextW).length * promoLineStep + 1.3;
    });
    mFy += 2 + 5;
    promoFromReportBullets.forEach((body) => {
      mFy += doc.splitTextToSize(body, promoListTextW).length * 4 + 1.4;
    });
    mFy += 1 + 5;
    promoSteps.forEach((step) => {
      const lines = doc.splitTextToSize(step, stepsBlockW);
      mFy += lines.length * 4 + 2.2;
    });
    mFy += 3;
    doc.splitTextToSize(promoClosingMuted, promoTextW).forEach(() => {
      mFy += 3.9;
    });
    const mBtnY = mFy + 6;
    const mContactY = mBtnY + btnHeight + 7;
    const promoCardPadBottom = 5.5;
    const promoCardH = Math.max(prodRibbonH + 8, mContactY + 4 + promoCardPadBottom - y);

    setFill([232, 226, 216]);
    doc.roundedRect(margin - 1.5, y - 1.5, contentWidth + 3, promoCardH + 3, 6.5, 6.5, "F");
    setFill(cardCream);
    doc.roundedRect(margin, y, contentWidth, promoCardH, 6, 6, "F");

    setDraw(goldLight);
    doc.setLineWidth(0.4);
    doc.roundedRect(margin, y, contentWidth, promoCardH, 6, 6, "S");
    setDraw(gold);
    doc.setLineWidth(1.35);
    doc.roundedRect(margin + 1.4, y + 1.4, contentWidth - 2.8, promoCardH - 2.8, 4.5, 4.5, "S");

    setFill(goldDark);
    doc.roundedRect(margin, y, contentWidth, prodRibbonH + 1.2, 6, 6, "F");
    doc.rect(margin, y + 3, contentWidth, prodRibbonH - 2, "F");
    doc.setFontSize(8.5);
    setColor(white);
    doc.text(
      "ЗАПИСЬ ПОД ВАШИ ЦИФРЫ ИЗ АУДИТА — СЕРВИС ЗАПИИСЬ",
      pageWidth / 2,
      y + 5.6,
      { align: "center" }
    );

    let prodY = y + prodRibbonH + 6;
    drawBrandLogo(pageWidth / 2, prodY + prodLogoDrop, 22);
    prodY += 14 + prodLogoDrop;

    doc.setFontSize(14);
    setColor(darkText);
    doc.text("Один сервис вместо хаоса в записи и напоминаниях", pageWidth / 2, prodY, { align: "center" });
    prodY += 6.5;

    doc.setFontSize(10.5);
    setColor(goldDark);
    doc.text(
      "запИИсь — запись с ИИ в Telegram, VK и MAX",
      pageWidth / 2,
      prodY,
      { align: "center" }
    );
    prodY += 6;

    doc.setFontSize(9.5);
    setColor(mutedText);
    doc.splitTextToSize(lossBridge, promoTextW).forEach((ln) => {
      doc.text(ln, pageWidth / 2, prodY, { align: "center" });
      prodY += 4.35;
    });

    prodY += 3;
    doc.setFontSize(9);
    setColor(gold);
    doc.text("ЧТО ДАЁТ СИСТЕМА", promoInnerX, prodY);
    prodY += 5;

    doc.setFontSize(9.5);
    setColor(darkText);
    let fy = prodY;
    promoBenefitsBullets.forEach((body) => {
      const w = doc.splitTextToSize(body, promoListTextW);
      w.forEach((line, li) => {
        const lineY = fy + li * promoLineStep;
        if (li === 0) {
          doc.text("-", promoBulletX, lineY);
          doc.text(line, promoTextX, lineY);
        } else {
          doc.text(line, promoTextX, lineY);
        }
      });
      fy += w.length * promoLineStep + 1.3;
    });

    fy += 2;
    doc.setFontSize(9);
    setColor(gold);
    doc.text("ИЗ ОТЧЁТА — В РАБОТУ", promoInnerX, fy);
    fy += 5;
    doc.setFontSize(9);
    setColor(darkText);
    promoFromReportBullets.forEach((body) => {
      const w = doc.splitTextToSize(body, promoListTextW);
      w.forEach((line, li) => {
        const lineY = fy + li * 4;
        if (li === 0) {
          doc.text("-", promoBulletX, lineY);
          doc.text(line, promoTextX, lineY);
        } else {
          doc.text(line, promoTextX, lineY);
        }
      });
      fy += w.length * 4 + 1.4;
    });

    fy += 1;
    doc.setFontSize(9);
    setColor(gold);
    doc.text("КАК ПРОХОДИТ РАЗБОР", promoInnerX, fy);
    fy += 5;
    doc.setFontSize(9);
    setColor(darkText);
    promoSteps.forEach((step) => {
      const lines = doc.splitTextToSize(step, stepsBlockW);
      lines.forEach((ln, li) => {
        doc.text(ln, promoInnerX + (li > 0 ? stepHang : 0), fy + li * 4);
      });
      fy += lines.length * 4 + 2.2;
    });

    fy += 3;
    doc.setFontSize(8.5);
    setColor(mutedText);
    doc.splitTextToSize(promoClosingMuted, promoTextW).forEach((ln) => {
      doc.text(ln, pageWidth / 2, fy, { align: "center" });
      fy += 3.9;
    });

    const btnRadius = btnHeight / 2;
    const btnTextSize = 12.5;
    const totalBtnsWidth = btnWidth * 2 + btnGap;
    const btn1X = (pageWidth - totalBtnsWidth) / 2;
    const btn2X = btn1X + btnWidth + btnGap;
    const btnY = fy + 6;

    function drawPromoCta(x, y, w, h, r, fillRgb, label, href) {
      const so = 0.5;
      setFill([198, 192, 184]);
      doc.roundedRect(x + so, y + so, w, h, r, r, "F");
      setFill(fillRgb);
      doc.roundedRect(x, y, w, h, r, r, "F");
      setDraw([255, 252, 248]);
      doc.setLineWidth(0.4);
      doc.roundedRect(x + 0.35, y + 0.35, w - 0.7, h - 0.7, r - 0.35, r - 0.35, "S");
      doc.setFontSize(btnTextSize);
      setColor(white);
      doc.text(label, x + w / 2, y + h * 0.65, { align: "center" });
      doc.link(x, y, w, h, { url: href });
    }

    const tgBlue = [32, 152, 220];
    drawPromoCta(btn1X, btnY, btnWidth, btnHeight, btnRadius, tgBlue, "Разбор в Telegram", "https://t.me/alexhenderson");
    drawPromoCta(btn2X, btnY, btnWidth, btnHeight, btnRadius, goldDark, "Тарифы и кейсы на сайте", "https://zapiis.ru");

    const contactY = btnY + btnHeight + 7;
    doc.setFontSize(8.5);
    setColor(mutedText);
    doc.text(
      "@alexhenderson — в первом сообщении: «аудит» + этот PDF (быстрее попадём в контекст)",
      pageWidth / 2,
      contactY,
      { align: "center" }
    );
    doc.text(
      "Ответ в рабочее время · покажем настройки под ваши цифры из отчёта",
      pageWidth / 2,
      contactY + 4,
      { align: "center" }
    );

    // Footer: без нумерации страниц
    const footerLineY = pageHeight - 3;
    const footerTextY = pageHeight - 10;
    for (let i = 1; i <= pageNum; i++) {
      doc.setPage(i);

      setFill(gold);
      doc.rect(0, footerLineY, pageWidth, 3, "F");

      doc.setFontSize(8);
      setColor(mutedText);
      doc.text("zapiis.ru/audit • " + new Date().toLocaleDateString("ru-RU"), pageWidth / 2, footerTextY, { align: "center" });
    }

    // Save
    doc.save("аудит-записи-" + new Date().toISOString().slice(0, 10) + ".pdf");
  }

  // ========== NEW: Premium HTML-based PDF with html2canvas ==========
  async function generatePdfPremium() {
    if (!auditData) {
      alert("Сначала заполните форму и рассчитайте потери");
      return;
    }

    if (typeof html2canvas === "undefined") {
      // Fallback to old method
      generatePdf();
      return;
    }

    const { jsPDF } = window.jspdf;
    if (!jsPDF) {
      alert("Ошибка загрузки PDF библиотеки. Попробуйте обновить страницу.");
      return;
    }

    const container = document.getElementById("pdf-report-container");
    if (!container) {
      generatePdf();
      return;
    }

    const m = auditData.metrics;
    const benchmark = benchmarks[auditData.nicheId] || benchmarks.other;

    // Helper functions
    function esc(s) { return String(s).replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
    function statusClass(status) {
      if (status === "critical") return "pdf-status-critical";
      if (status === "warning") return "pdf-status-warning";
      return "pdf-status-good";
    }
    function statusLabel(status) {
      if (status === "critical") return "Критично";
      if (status === "warning") return "Требует внимания";
      return "В норме";
    }

    // Build problems list
    const problems = [];
    if (auditData.noShowPercent > benchmark.noShowRate) {
      problems.push("Неявки (" + auditData.noShowPercent + "%) выше бенчмарка (" + benchmark.noShowRate + "%)");
    }
    if (m.loadPercent < benchmark.loadRate) {
      problems.push("Загрузка (" + m.loadPercent + "%) ниже оптимума (" + benchmark.loadRate + "%)");
    }
    if (!auditData.hasOnline) {
      problems.push("Нет онлайн-записи — теряете клиентов в нерабочее время");
    }
    if (!auditData.hasReminders) {
      problems.push("Нет напоминаний — повышенный процент неявок");
    }
    if (m.manualHours > 15) {
      problems.push("Админ тратит " + m.manualHours + "+ ч/мес на ручную запись");
    }
    if (problems.length === 0) {
      problems.push("Показатели в пределах нормы для вашей ниши");
    }

    // Build recommendations
    const recs = [];
    if (auditData.noShowPercent >= 8) {
      recs.push({
        title: "Снизить неявки",
        items: [
          "Напоминание за 24 часа до визита",
          "Повторное напоминание за 1-2 часа",
          "Просить подтверждение",
          "Депозит для дорогих услуг"
        ],
        result: "−40-60% неявок = +" + formatNumber(Math.round(m.noShowLoss * 0.5)) + " ₽/мес",
        status: "critical"
      });
    }
    if (m.manualHours >= 8) {
      recs.push({
        title: "Автоматизировать запись",
        items: [
          "Онлайн-запись (сайт, соцсети, мессенджеры)",
          "Синхронизация календаря",
          "Самостоятельный перенос клиентом"
        ],
        result: "−70-80% времени = " + Math.round(m.manualHours * 0.75) + " ч/мес свободно",
        status: "warning"
      });
    }
    if (!auditData.hasOnline) {
      recs.push({
        title: "Включить запись 24/7",
        items: [
          "Виджет записи на сайт",
          "Запись в Telegram/VK",
          "Свободные слоты в реальном времени"
        ],
        result: "ориентир +" + auditData.afterHoursPercent + "% обращений вне смены → до +" + formatNumber(m.afterHoursLoss) + " ₽/мес",
        status: "warning"
      });
    }
    if (m.loadPercent < 65) {
      recs.push({
        title: "Повысить загрузку",
        items: [
          "Скидки или бонусы в слабые слоты (10–20%)",
          "Пакеты и акции на «тихие» дни недели",
          "Реферальная программа и напоминание записаться снова",
          "Профиль в картах и соцсетях с актуальным графиком",
        ],
        result: "+10–15% загрузки ориентир = +" + formatNumber(m.unusedCapacityValue) + " ₽/мес",
        status: "warning",
      });
    }
    if (auditData.cancellationPercent >= 8 || m.lateCancelLoss >= 8000) {
      const lateCancelOrientir = Math.round(m.lateCancelLoss * 0.35);
      recs.push({
        title: "Снизить потери от отмен",
        items: [
          "Явный срок бесплатной отмены при записи (например, за 24–48 ч)",
          "Лист ожидания на слоты от поздних отмен",
          "Просьба переносить заранее, а не отменять в последний момент",
          "Предопозит на пиковые часы или длительные слоты",
        ],
        result:
          "ориентир −30–40% «пустых» слотов от поздних отмен → до +" +
          formatNumber(lateCancelOrientir) +
          " ₽/мес",
        status: m.lateCancelLoss > 20000 ? "critical" : "warning",
      });
    }

    // Noshow status
    const noShowStatus = auditData.noShowPercent > benchmark.noShowRate + 5 ? "critical" :
                         auditData.noShowPercent > benchmark.noShowRate ? "warning" : "good";
    const loadStatus = m.loadPercent < 50 ? "critical" : m.loadPercent < benchmark.loadRate ? "warning" : "good";
    const manualStatus = m.manualHours > 20 ? "critical" : m.manualHours > 10 ? "warning" : "good";

    // Total potential savings (same formula as classic PDF)
    const totalPotential = computeConservativeReturnPotential(m);

    // Build 30-day action plan (reuse logic from old PDF)
    function takeThreeTasks(primary, secondary) {
      const seen = new Set();
      const out = [];
      function add(list) {
        for (const item of list) {
          if (!item || seen.has(item)) continue;
          seen.add(item);
          out.push(item);
          if (out.length >= 3) return;
        }
      }
      add(primary);
      if (out.length < 3) add(secondary);
      const pad = [
        "Закрепить ответственного за показатели записи",
        "Раз в неделю сверять календарь с фактической занятостью",
        "Через 30 дней повторить аудит и сравнить динамику",
      ];
      if (out.length < 3) add(pad);
      return out.slice(0, 3);
    }

    function buildActionPlanWeeks() {
      const d = auditData;
      const mk = m;
      const b = benchmark;

      const w1 = [];
      if (!d.hasReminders) {
        w1.push("Включить напоминания за 24 ч до визита");
      } else if (d.noShowPercent > b.noShowRate) {
        w1.push("Усилить цепочку: второе напоминание за 1–2 ч");
      }
      if (d.noShowPercent >= b.noShowRate) {
        w1.push("Озвучить клиентам политику неявок и отмен");
      }
      if (!d.hasOnline) {
        w1.push("Вынести ссылку на запись в шапку профиля");
      }
      const w1fb = [
        "Актуализировать цены на всех каналах",
        "Проверить совпадение телефона и графика везде",
        "Ответ на запрос о записи до 15 минут",
      ];
      const week1 = takeThreeTasks(w1, w1fb);

      const w2 = [];
      if (!d.hasOnline) {
        w2.push("Сравнить 2–3 варианта онлайн-записи");
      }
      w2.push("Скрипт подтверждения: дата, время, специалист");
      w2.push("Заполнить Google Бизнес-профиль");
      if (mk.manualHours >= 8) {
        w2.push("Свести календари специалистов в одну систему");
      }
      const w2fb = [
        "Шаблоны ответов на типовые вопросы",
        "Короткий FAQ: как записаться и отменить",
      ];
      const week2 = takeThreeTasks(w2, w2fb);

      const w3 = [];
      if (!d.hasOnline) {
        w3.push("Запустить запись 24/7 (сайт, Telegram, VK)");
      } else {
        w3.push("Включить самостоятельный перенос слота");
      }
      if (mk.loadPercent < 65) {
        w3.push("Акция на слабые дни (загрузка " + mk.loadPercent + "%)");
      }
      w3.push("Системно собирать отзывы после визита");
      const w3fb = [
        "Чек-лист: нет ли двойных записей",
        "Обучить персонал сценарию переноса",
      ];
      const week3 = takeThreeTasks(w3, w3fb);

      const w4 = [];
      w4.push("Неявки: " + d.noShowPercent + "% → цель " + b.noShowRate + "%");
      w4.push("Ручная запись: сократить на 25–30%");
      w4.push("Повторить аудит с новыми цифрами");
      const week4 = w4.slice(0, 3);

      return [
        { title: "Неделя 1: Быстрые победы", tasks: week1 },
        { title: "Неделя 2: Оптимизация", tasks: week2 },
        { title: "Неделя 3: Внедрение", tasks: week3 },
        { title: "Неделя 4: Анализ", tasks: week4 },
      ];
    }

    const actionWeeks = buildActionPlanWeeks();

    // Build pie chart data for loss structure
    const lossData = [
      { label: "Неявки", value: m.noShowLoss, color: "#d24138" },
      { label: "Ручная запись", value: m.adminBookingCost, color: "#e69123" },
      { label: "Упущено ночью", value: m.afterHoursLoss, color: "#2098dc" },
      { label: "Поздние отмены", value: m.lateCancelLoss, color: "#8b5cf6" },
    ].filter(d => d.value > 0);

    const lossTotal = lossData.reduce((s, d) => s + d.value, 0);

    // Generate SVG pie chart
    function generatePieChartSvg(data, total, size = 200) {
      if (data.length === 0 || total === 0) return "";

      const cx = size / 2;
      const cy = size / 2;
      const r = size / 2 - 10;

      let currentAngle = -90; // Start from top
      const paths = [];

      data.forEach((d, i) => {
        const angle = (d.value / total) * 360;
        const startAngle = currentAngle;
        const endAngle = currentAngle + angle;

        const startRad = (startAngle * Math.PI) / 180;
        const endRad = (endAngle * Math.PI) / 180;

        const x1 = cx + r * Math.cos(startRad);
        const y1 = cy + r * Math.sin(startRad);
        const x2 = cx + r * Math.cos(endRad);
        const y2 = cy + r * Math.sin(endRad);

        const largeArc = angle > 180 ? 1 : 0;

        paths.push(`<path d="M ${cx} ${cy} L ${x1} ${y1} A ${r} ${r} 0 ${largeArc} 1 ${x2} ${y2} Z" fill="${d.color}" />`);

        currentAngle = endAngle;
      });

      return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">${paths.join("")}</svg>`;
    }

    // Статичный QR (файл qr-telegram.png рядом с index.html; заливка через upload_audit_ftp.py)
    const qrImgSrc = new URL("qr-telegram.png", window.location.href).href;
    const qrCodeHtml = `<img src="${qrImgSrc}" width="140" height="140" alt="QR Telegram @alexhenderson" crossorigin="anonymous" style="display:block;border-radius:12px;background:#fff;object-fit:contain;" />`;

    // Build HTML pages
    const pages = [];

    // ===== PAGE 0: Premium Cover =====
    pages.push(`
      <div class="pdf-page pdf-page-cover">
        <div class="pdf-cover-bg"></div>
        <div class="pdf-cover-content">
          <div class="pdf-cover-logo">зап<span class="pdf-ii">ИИ</span>сь</div>
          <div class="pdf-cover-title">АУДИТ ЗАПИСИ</div>
          <div class="pdf-cover-divider"></div>
          <div class="pdf-cover-for">Подготовлено для:</div>
          <div class="pdf-cover-niche">${esc(benchmark.name)}</div>
          <div class="pdf-cover-date">${new Date().toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" })}</div>
          <div class="pdf-cover-loss">
            <div class="pdf-cover-loss-label">Выявлено потерь</div>
            <div class="pdf-cover-loss-value">${formatNumber(m.totalLoss)} ₽/мес</div>
          </div>
          <div class="pdf-cover-url">zapiis.ru/audit</div>
        </div>
      </div>
    `);

    // ===== PAGE 1: Summary + Pie Chart =====
    const pieChartHtml = generatePieChartSvg(lossData, lossTotal, 180);
    const legendHtml = lossData.map(d => `
      <div class="pdf-legend-item">
        <span class="pdf-legend-dot" style="background: ${d.color}"></span>
        <span class="pdf-legend-label">${esc(d.label)}</span>
        <span class="pdf-legend-value">${formatNumber(d.value)} ₽ (${Math.round(d.value / lossTotal * 100)}%)</span>
      </div>
    `).join("");

    pages.push(`
      <div class="pdf-page">
        <div class="pdf-header-bar"></div>
        <div class="pdf-content">
          <div class="pdf-section-title-main">Структура потерь</div>

          <div class="pdf-chart-section">
            <div class="pdf-pie-container">
              ${pieChartHtml}
              <div class="pdf-pie-center">
                <div class="pdf-pie-total">${formatNumber(m.totalLoss)}</div>
                <div class="pdf-pie-unit">₽/мес</div>
              </div>
            </div>
            <div class="pdf-legend">
              ${legendHtml}
              <div class="pdf-legend-total">
                <span>Итого за год:</span>
                <strong class="pdf-critical">${formatNumber(m.totalLossYear)} ₽</strong>
              </div>
            </div>
          </div>

          <div class="pdf-profile-card">
            <div class="pdf-profile-title">ПРОФИЛЬ БИЗНЕСА</div>
            <div class="pdf-profile-grid">
              <div class="pdf-profile-item"><span class="pdf-label">Ниша:</span> ${esc(benchmark.name)}</div>
              <div class="pdf-profile-item"><span class="pdf-label">Специалистов:</span> ${auditData.masters}</div>
              <div class="pdf-profile-item"><span class="pdf-label">Записей в день:</span> ${auditData.bookingsDay}</div>
              <div class="pdf-profile-item"><span class="pdf-label">Режим:</span> ${auditData.workHours} ч/день, ${auditData.workDays} дн/нед</div>
              <div class="pdf-profile-item"><span class="pdf-label">Средний чек:</span> ${formatNumber(auditData.avgCheck)} ₽</div>
              <div class="pdf-profile-item"><span class="pdf-label">Город:</span> ${esc(auditData.city)}</div>
            </div>
          </div>

          <div class="pdf-section">
            <div class="pdf-section-title">Ключевые проблемы</div>
            <ul class="pdf-bullet-list pdf-bullet-critical">
              ${problems.map(p => `<li>${esc(p)}</li>`).join("")}
            </ul>
          </div>
        </div>
        <div class="pdf-footer">
          <div class="pdf-footer-bar"></div>
          <div class="pdf-footer-text">zapiis.ru/audit • ${new Date().toLocaleDateString("ru-RU")}</div>
        </div>
      </div>
    `);

    // ===== PAGE 2: Detailed Metrics =====
    pages.push(`
      <div class="pdf-page">
        <div class="pdf-header-bar"></div>
        <div class="pdf-content">
          <div class="pdf-section-title">Детальный анализ метрик</div>

          <div class="pdf-metrics-grid">
            <div class="pdf-metric-card ${statusClass(noShowStatus)}">
              <div class="pdf-metric-status">${statusLabel(noShowStatus)}</div>
              <div class="pdf-metric-label">НЕЯВКИ (NO-SHOW)</div>
              <div class="pdf-metric-value">${auditData.noShowPercent}%</div>
              <div class="pdf-metric-detail">Бенчмарк: ${benchmark.noShowRate}% | Потери: ${formatNumber(m.noShowMarginLoss)} ₽</div>
            </div>
            <div class="pdf-metric-card ${statusClass(loadStatus)}">
              <div class="pdf-metric-status">${statusLabel(loadStatus)}</div>
              <div class="pdf-metric-label">ЗАГРУЗКА МАСТЕРОВ</div>
              <div class="pdf-metric-value">${m.loadPercent}%</div>
              <div class="pdf-metric-detail">Бенчмарк: ${benchmark.loadRate}% | Свободно: ${m.unusedSlots} слотов</div>
            </div>
            <div class="pdf-metric-card ${statusClass(manualStatus)}">
              <div class="pdf-metric-status">${statusLabel(manualStatus)}</div>
              <div class="pdf-metric-label">РУЧНАЯ ЗАПИСЬ</div>
              <div class="pdf-metric-value">${m.manualHours} ч/мес</div>
              <div class="pdf-metric-detail">${auditData.manualPercent}% записей | Стоимость: ${formatNumber(m.adminBookingCost)} ₽</div>
            </div>
            <div class="pdf-metric-card ${statusClass(!auditData.hasOnline ? 'critical' : 'good')}">
              <div class="pdf-metric-status">${!auditData.hasOnline ? 'Критично' : 'В норме'}</div>
              <div class="pdf-metric-label">УПУЩЕНО В НЕРАБОЧЕЕ ВРЕМЯ</div>
              <div class="pdf-metric-value">${formatNumber(m.afterHoursLoss)} ₽</div>
              <div class="pdf-metric-detail">${auditData.hasOnline ? "Онлайн-запись есть" : "~" + m.afterHoursBookings + " записей упущено"}</div>
            </div>
            <div class="pdf-metric-card pdf-status-good">
              <div class="pdf-metric-status">Справка</div>
              <div class="pdf-metric-label">LTV КЛИЕНТА</div>
              <div class="pdf-metric-value">${formatNumber(m.customerLTV)} ₽</div>
              <div class="pdf-metric-detail">Повторных: ${auditData.repeatRate}% | ~${m.avgVisitsPerYear} визитов/год</div>
            </div>
            <div class="pdf-metric-card ${statusClass(m.lateCancelLoss > 20000 ? 'critical' : m.lateCancelLoss > 10000 ? 'warning' : 'good')}">
              <div class="pdf-metric-status">${m.lateCancelLoss > 20000 ? 'Критично' : m.lateCancelLoss > 10000 ? 'Требует внимания' : 'В норме'}</div>
              <div class="pdf-metric-label">ПОЗДНИЕ ОТМЕНЫ</div>
              <div class="pdf-metric-value">${formatNumber(m.lateCancelLoss)} ₽/мес</div>
              <div class="pdf-metric-detail">~${m.lateCancel} отмен без возможности заполнить</div>
            </div>
          </div>

          <div class="pdf-benchmarks">
            <div class="pdf-subsection-title">Сравнение с бенчмарками отрасли</div>
            <div class="pdf-benchmark-row">
              <span class="pdf-benchmark-label">Процент неявок (меньше = лучше)</span>
              <div class="pdf-progress-bar">
                <div class="pdf-progress-bg"></div>
                <div class="pdf-progress-fill ${auditData.noShowPercent <= benchmark.noShowRate ? 'pdf-fill-good' : 'pdf-fill-bad'}" style="width: ${Math.min(100, (auditData.noShowPercent / 30) * 100)}%"></div>
                <div class="pdf-progress-marker" style="left: ${(benchmark.noShowRate / 30) * 100}%"></div>
              </div>
              <span class="pdf-benchmark-value">${auditData.noShowPercent}%</span>
            </div>
            <div class="pdf-benchmark-hint">Бенчмарк: ${benchmark.noShowRate}%</div>

            <div class="pdf-benchmark-row">
              <span class="pdf-benchmark-label">Загрузка расписания (больше = лучше)</span>
              <div class="pdf-progress-bar">
                <div class="pdf-progress-bg"></div>
                <div class="pdf-progress-fill ${m.loadPercent >= benchmark.loadRate ? 'pdf-fill-good' : 'pdf-fill-bad'}" style="width: ${m.loadPercent}%"></div>
                <div class="pdf-progress-marker" style="left: ${benchmark.loadRate}%"></div>
              </div>
              <span class="pdf-benchmark-value">${m.loadPercent}%</span>
            </div>
            <div class="pdf-benchmark-hint">Бенчмарк: ${benchmark.loadRate}%</div>
          </div>
        </div>
        <div class="pdf-footer">
          <div class="pdf-footer-bar"></div>
          <div class="pdf-footer-text">zapiis.ru/audit • ${new Date().toLocaleDateString("ru-RU")}</div>
        </div>
      </div>
    `);

    // ===== PAGE 3: Recommendations =====
    const recsHtml = recs.map((r, i) => `
      <div class="pdf-rec-card ${statusClass(r.status)}">
        <div class="pdf-rec-title">${i + 1}. ${esc(r.title)}</div>
        <ul class="pdf-rec-list">
          ${r.items.map(item => `<li>${esc(item)}</li>`).join("")}
        </ul>
        <div class="pdf-rec-result">→ ${esc(r.result)}</div>
      </div>
    `).join("");

    pages.push(`
      <div class="pdf-page">
        <div class="pdf-header-bar"></div>
        <div class="pdf-content">
          <div class="pdf-section-title">Рекомендации по исправлению</div>

          <div class="pdf-recs-grid">
            ${recsHtml}
            <div class="pdf-rec-card pdf-status-good">
              <div class="pdf-rec-title">${recs.length + 1}. Общие практики</div>
              <ul class="pdf-rec-list">
                <li>Показывать цены открыто на всех каналах</li>
                <li>Просить отзывы после каждого визита</li>
                <li>Предлагать записаться на следующий визит до ухода</li>
                <li>Отвечать на запросы в течение 15 минут</li>
              </ul>
            </div>
          </div>

          <div class="pdf-potential-card">
            <div class="pdf-potential-label">ПОТЕНЦИАЛ ВОЗВРАТА</div>
            <div class="pdf-potential-row">
              <div class="pdf-potential-item">
                <span class="pdf-potential-value">${formatNumber(totalPotential)} ₽</span>
                <span class="pdf-potential-period">в месяц</span>
              </div>
              <div class="pdf-potential-item">
                <span class="pdf-potential-value">${formatNumber(totalPotential * 12)} ₽</span>
                <span class="pdf-potential-period">в год</span>
              </div>
            </div>
            <div class="pdf-potential-note">Консервативный ориентир при внедрении напоминаний, онлайн-записи и автоматизации</div>
          </div>
        </div>
        <div class="pdf-footer">
          <div class="pdf-footer-bar"></div>
          <div class="pdf-footer-text">zapiis.ru/audit • ${new Date().toLocaleDateString("ru-RU")}</div>
        </div>
      </div>
    `);

    // ===== PAGE 4: 30-Day Action Plan =====
    const weeksHtml = actionWeeks.map((week, i) => `
      <div class="pdf-week-card">
        <div class="pdf-week-badge">${i + 1}</div>
        <div class="pdf-week-content">
          <div class="pdf-week-title">${esc(week.title)}</div>
          <ul class="pdf-week-tasks">
            ${week.tasks.map(t => `<li>${esc(t)}</li>`).join("")}
          </ul>
        </div>
      </div>
    `).join("");

    pages.push(`
      <div class="pdf-page">
        <div class="pdf-header-bar"></div>
        <div class="pdf-content">
          <div class="pdf-section-title-main">30-дневный план действий</div>
          <p class="pdf-plan-intro">Персонализированный план на основе ваших метрик. Каждую неделю — 3 конкретных шага.</p>

          <div class="pdf-weeks-grid">
            ${weeksHtml}
          </div>
        </div>
        <div class="pdf-footer">
          <div class="pdf-footer-bar"></div>
          <div class="pdf-footer-text">zapiis.ru/audit • ${new Date().toLocaleDateString("ru-RU")}</div>
        </div>
      </div>
    `);

    // ===== PAGE 5: CTA with QR =====
    pages.push(`
      <div class="pdf-page">
        <div class="pdf-header-bar"></div>
        <div class="pdf-content pdf-content-center">
          <div class="pdf-cta-card">
            <div class="pdf-cta-ribbon">ЗАПИСЬ ПОД ВАШИ ЦИФРЫ ИЗ АУДИТА</div>
            <div class="pdf-logo pdf-logo-lg">зап<span class="pdf-ii">ИИ</span>сь</div>
            <div class="pdf-cta-headline">Один сервис вместо хаоса в записи</div>
            <div class="pdf-cta-subhead">Онлайн-запись в Telegram, VK и MAX</div>

            <ul class="pdf-cta-benefits">
              <li>Напоминания за 24 ч и 1 ч до визита — меньше неявок</li>
              <li>Запись 24/7 без участия администратора</li>
              <li>Единый календарь для всех специалистов</li>
              <li>Дашборд с загрузкой и аналитикой</li>
            </ul>

            <div class="pdf-cta-qr-section">
              <div class="pdf-cta-qr">
                ${qrCodeHtml}
                <div class="pdf-qr-label">Сканируйте для связи</div>
              </div>
              <div class="pdf-cta-steps">
                <div class="pdf-step"><span class="pdf-step-num">1.</span> Напишите в Telegram: @alexhenderson</div>
                <div class="pdf-step"><span class="pdf-step-num">2.</span> Приложите этот PDF для контекста</div>
                <div class="pdf-step"><span class="pdf-step-num">3.</span> Разберём настройки за 15 минут</div>
              </div>
            </div>

            <div class="pdf-cta-buttons">
              <div class="pdf-cta-btn pdf-cta-btn-tg">Telegram: @alexhenderson</div>
              <div class="pdf-cta-btn pdf-cta-btn-site">Сайт: zapiis.ru</div>
            </div>

            <div class="pdf-cta-note">Ответ в рабочее время · покажем настройки под ваши цифры из отчёта</div>
          </div>
        </div>
        <div class="pdf-footer">
          <div class="pdf-footer-bar"></div>
          <div class="pdf-footer-text">zapiis.ru/audit • ${new Date().toLocaleDateString("ru-RU")}</div>
        </div>
      </div>
    `);

    // CSS for PDF
    const pdfStyles = `
      <style>
        .pdf-page {
          width: 800px;
          min-height: 1131px;
          background: #fcf9f4;
          position: relative;
          padding: 0;
          box-sizing: border-box;
          font-family: 'Outfit', 'Segoe UI', system-ui, sans-serif;
          color: #26221e;
          page-break-after: always;
        }
        .pdf-header-bar {
          height: 6px;
          background: linear-gradient(90deg, #c9a86c 0%, #a67c3d 100%);
        }
        .pdf-content {
          padding: 40px 50px 80px;
        }
        .pdf-content-center {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          min-height: 1000px;
        }
        .pdf-logo {
          font-size: 32px;
          font-weight: 600;
          text-align: center;
          color: #8e6c3a;
          margin-bottom: 4px;
        }
        .pdf-logo-lg {
          font-size: 42px;
          margin-bottom: 16px;
        }
        .pdf-ii {
          color: #c9a86c;
          font-weight: 700;
        }
        .pdf-url {
          text-align: center;
          font-size: 14px;
          color: #69625a;
          margin-bottom: 24px;
        }
        .pdf-title {
          font-size: 36px;
          font-weight: 600;
          text-align: center;
          margin: 0 0 8px;
          letter-spacing: 2px;
        }
        .pdf-subtitle {
          font-size: 16px;
          color: #69625a;
          text-align: center;
          margin: 0 0 32px;
        }
        .pdf-profile-card {
          background: #fff;
          border: 2px solid #dcd4c5;
          border-radius: 12px;
          padding: 20px 24px;
          margin-bottom: 24px;
        }
        .pdf-profile-title {
          font-size: 14px;
          font-weight: 600;
          color: #c9a86c;
          margin-bottom: 12px;
          letter-spacing: 1px;
        }
        .pdf-profile-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 8px 32px;
        }
        .pdf-profile-item {
          font-size: 14px;
        }
        .pdf-label {
          color: #69625a;
        }
        .pdf-loss-card {
          background: linear-gradient(135deg, #d24138 0%, #b83530 100%);
          color: #fff;
          border-radius: 12px;
          padding: 24px;
          text-align: center;
          margin-bottom: 16px;
          box-shadow: 0 4px 20px rgba(210, 65, 56, 0.3);
        }
        .pdf-loss-label {
          font-size: 14px;
          font-weight: 500;
          letter-spacing: 1px;
          margin-bottom: 8px;
        }
        .pdf-loss-value {
          font-size: 48px;
          font-weight: 700;
        }
        .pdf-year-row {
          display: flex;
          justify-content: space-between;
          background: #f1ece4;
          border-radius: 8px;
          padding: 14px 20px;
          margin-bottom: 28px;
          font-size: 14px;
        }
        .pdf-critical {
          color: #d24138;
        }
        .pdf-section {
          margin-bottom: 20px;
        }
        .pdf-section-title {
          font-size: 20px;
          font-weight: 600;
          margin-bottom: 16px;
          padding-left: 14px;
          border-left: 4px solid #c9a86c;
        }
        .pdf-subsection-title {
          font-size: 16px;
          font-weight: 500;
          color: #c9a86c;
          margin-bottom: 12px;
        }
        .pdf-bullet-list {
          margin: 0;
          padding-left: 24px;
          font-size: 14px;
          line-height: 1.8;
        }
        .pdf-metrics-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 16px;
          margin-bottom: 32px;
        }
        .pdf-metric-card {
          background: #fff;
          border-radius: 10px;
          padding: 16px;
          position: relative;
          overflow: hidden;
        }
        .pdf-metric-card::before {
          content: '';
          position: absolute;
          top: 0;
          left: 0;
          right: 0;
          height: 4px;
        }
        .pdf-status-critical::before { background: #d24138; }
        .pdf-status-warning::before { background: #e69123; }
        .pdf-status-good::before { background: #2ea05f; }
        .pdf-metric-status {
          font-size: 10px;
          font-weight: 600;
          text-transform: uppercase;
          letter-spacing: 0.5px;
          margin-bottom: 4px;
        }
        .pdf-status-critical .pdf-metric-status { color: #d24138; }
        .pdf-status-warning .pdf-metric-status { color: #e69123; }
        .pdf-status-good .pdf-metric-status { color: #2ea05f; }
        .pdf-metric-label {
          font-size: 11px;
          color: #69625a;
          text-transform: uppercase;
          letter-spacing: 0.5px;
          margin-bottom: 6px;
        }
        .pdf-metric-value {
          font-size: 28px;
          font-weight: 600;
        }
        .pdf-status-critical .pdf-metric-value { color: #d24138; }
        .pdf-status-warning .pdf-metric-value { color: #e69123; }
        .pdf-status-good .pdf-metric-value { color: #2ea05f; }
        .pdf-metric-detail {
          font-size: 11px;
          color: #69625a;
          margin-top: 6px;
        }
        .pdf-benchmarks {
          margin-top: 24px;
        }
        .pdf-benchmark-row {
          display: flex;
          align-items: center;
          gap: 12px;
          margin-bottom: 4px;
        }
        .pdf-benchmark-label {
          flex: 0 0 220px;
          font-size: 13px;
        }
        .pdf-progress-bar {
          flex: 1;
          height: 12px;
          position: relative;
          border-radius: 6px;
          overflow: visible;
        }
        .pdf-progress-bg {
          position: absolute;
          inset: 0;
          background: #e8e3db;
          border-radius: 6px;
        }
        .pdf-progress-fill {
          position: absolute;
          top: 0;
          left: 0;
          height: 100%;
          border-radius: 6px;
        }
        .pdf-fill-good { background: #2ea05f; }
        .pdf-fill-bad { background: #d24138; }
        .pdf-progress-marker {
          position: absolute;
          top: -4px;
          width: 3px;
          height: 20px;
          background: #26221e;
          border-radius: 1px;
        }
        .pdf-benchmark-value {
          flex: 0 0 50px;
          text-align: right;
          font-weight: 600;
          font-size: 14px;
        }
        .pdf-benchmark-hint {
          font-size: 11px;
          color: #69625a;
          margin-bottom: 16px;
          padding-left: 232px;
        }
        .pdf-recs-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 16px;
          margin-bottom: 24px;
        }
        .pdf-rec-card {
          background: #fff;
          border-radius: 10px;
          padding: 16px;
          position: relative;
          overflow: hidden;
        }
        .pdf-rec-card::before {
          content: '';
          position: absolute;
          top: 0;
          left: 0;
          width: 4px;
          height: 100%;
        }
        .pdf-rec-title {
          font-size: 14px;
          font-weight: 600;
          margin-bottom: 10px;
          padding-left: 8px;
        }
        .pdf-status-critical .pdf-rec-title { color: #d24138; }
        .pdf-status-warning .pdf-rec-title { color: #e69123; }
        .pdf-status-good .pdf-rec-title { color: #2ea05f; }
        .pdf-rec-list {
          margin: 0 0 10px;
          padding-left: 24px;
          font-size: 12px;
          line-height: 1.7;
          color: #26221e;
        }
        .pdf-rec-result {
          font-size: 12px;
          font-weight: 500;
          padding-left: 8px;
        }
        .pdf-status-critical .pdf-rec-result { color: #d24138; }
        .pdf-status-warning .pdf-rec-result { color: #e69123; }
        .pdf-status-good .pdf-rec-result { color: #2ea05f; }
        .pdf-potential-card {
          background: linear-gradient(135deg, #2ea05f 0%, #228b4a 100%);
          color: #fff;
          border-radius: 12px;
          padding: 24px;
          text-align: center;
        }
        .pdf-potential-label {
          font-size: 12px;
          font-weight: 500;
          letter-spacing: 1px;
          margin-bottom: 12px;
        }
        .pdf-potential-row {
          display: flex;
          justify-content: center;
          gap: 48px;
          margin-bottom: 12px;
        }
        .pdf-potential-item {
          display: flex;
          flex-direction: column;
        }
        .pdf-potential-value {
          font-size: 32px;
          font-weight: 700;
        }
        .pdf-potential-period {
          font-size: 12px;
          opacity: 0.85;
        }
        .pdf-potential-note {
          font-size: 12px;
          opacity: 0.85;
        }
        .pdf-cta-card {
          background: #fffcf8;
          border: 3px solid #c9a86c;
          border-radius: 16px;
          padding: 40px;
          text-align: center;
          max-width: 600px;
          box-shadow: 0 8px 40px rgba(201, 168, 108, 0.15);
        }
        .pdf-cta-ribbon {
          background: #8e6c3a;
          color: #fff;
          font-size: 11px;
          font-weight: 600;
          letter-spacing: 1px;
          padding: 8px 24px;
          border-radius: 6px;
          display: inline-block;
          margin-bottom: 24px;
        }
        .pdf-cta-headline {
          font-size: 24px;
          font-weight: 600;
          margin-bottom: 8px;
        }
        .pdf-cta-subhead {
          font-size: 16px;
          color: #8e6c3a;
          margin-bottom: 24px;
        }
        .pdf-cta-benefits {
          text-align: left;
          margin: 0 auto 24px;
          padding-left: 24px;
          max-width: 400px;
          font-size: 14px;
          line-height: 2;
        }
        .pdf-cta-steps {
          text-align: left;
          margin: 0 auto 24px;
          max-width: 400px;
        }
        .pdf-step {
          font-size: 14px;
          margin-bottom: 8px;
        }
        .pdf-step-num {
          color: #c9a86c;
          font-weight: 600;
        }
        .pdf-cta-buttons {
          display: flex;
          justify-content: center;
          gap: 16px;
          margin-bottom: 20px;
        }
        .pdf-cta-btn {
          padding: 14px 28px;
          border-radius: 100px;
          font-size: 14px;
          font-weight: 600;
          color: #fff;
        }
        .pdf-cta-btn-tg {
          background: linear-gradient(135deg, #2098dc 0%, #1a7ab8 100%);
        }
        .pdf-cta-btn-site {
          background: linear-gradient(135deg, #a67c3d 0%, #8e6c3a 100%);
        }
        .pdf-cta-note {
          font-size: 12px;
          color: #69625a;
        }
        .pdf-footer {
          position: absolute;
          bottom: 0;
          left: 0;
          right: 0;
        }
        .pdf-footer-bar {
          height: 6px;
          background: linear-gradient(90deg, #c9a86c 0%, #a67c3d 100%);
        }
        .pdf-footer-text {
          text-align: center;
          font-size: 11px;
          color: #69625a;
          padding: 8px 0;
        }

        /* Cover page styles */
        .pdf-page-cover {
          background: linear-gradient(180deg, #1a1510 0%, #0a0806 100%);
        }
        .pdf-cover-bg {
          position: absolute;
          top: 0;
          left: 0;
          right: 0;
          bottom: 0;
          background: radial-gradient(ellipse at 50% 30%, rgba(201, 168, 108, 0.15) 0%, transparent 60%);
        }
        .pdf-cover-content {
          position: relative;
          z-index: 1;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          min-height: 1131px;
          padding: 60px;
          box-sizing: border-box;
          text-align: center;
        }
        .pdf-cover-logo {
          font-size: 56px;
          font-weight: 600;
          color: #dcd4c5;
          margin-bottom: 32px;
        }
        .pdf-cover-title {
          font-size: 48px;
          font-weight: 600;
          color: #f5f0e8;
          letter-spacing: 4px;
          margin-bottom: 24px;
        }
        .pdf-cover-divider {
          width: 120px;
          height: 3px;
          background: linear-gradient(90deg, transparent, #c9a86c, transparent);
          margin-bottom: 32px;
        }
        .pdf-cover-for {
          font-size: 14px;
          color: #9c8f7e;
          text-transform: uppercase;
          letter-spacing: 2px;
          margin-bottom: 8px;
        }
        .pdf-cover-niche {
          font-size: 28px;
          font-weight: 500;
          color: #c9a86c;
          margin-bottom: 24px;
        }
        .pdf-cover-date {
          font-size: 14px;
          color: #69625a;
          margin-bottom: 48px;
        }
        .pdf-cover-loss {
          background: rgba(210, 65, 56, 0.15);
          border: 2px solid rgba(210, 65, 56, 0.4);
          border-radius: 16px;
          padding: 24px 48px;
          margin-bottom: 48px;
        }
        .pdf-cover-loss-label {
          font-size: 12px;
          color: #d24138;
          text-transform: uppercase;
          letter-spacing: 1px;
          margin-bottom: 8px;
        }
        .pdf-cover-loss-value {
          font-size: 42px;
          font-weight: 700;
          color: #d24138;
        }
        .pdf-cover-url {
          font-size: 14px;
          color: #69625a;
        }

        /* Chart section styles */
        .pdf-section-title-main {
          font-size: 28px;
          font-weight: 600;
          margin-bottom: 24px;
          text-align: center;
          color: #26221e;
        }
        .pdf-chart-section {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 48px;
          margin-bottom: 32px;
          padding: 24px;
          background: #fff;
          border-radius: 16px;
          border: 1px solid #dcd4c5;
        }
        .pdf-pie-container {
          position: relative;
          width: 180px;
          height: 180px;
        }
        .pdf-pie-center {
          position: absolute;
          top: 50%;
          left: 50%;
          transform: translate(-50%, -50%);
          text-align: center;
          background: #fcf9f4;
          border-radius: 50%;
          width: 100px;
          height: 100px;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
        }
        .pdf-pie-total {
          font-size: 22px;
          font-weight: 700;
          color: #d24138;
        }
        .pdf-pie-unit {
          font-size: 12px;
          color: #69625a;
        }
        .pdf-legend {
          display: flex;
          flex-direction: column;
          gap: 12px;
        }
        .pdf-legend-item {
          display: flex;
          align-items: center;
          gap: 12px;
          font-size: 14px;
        }
        .pdf-legend-dot {
          width: 16px;
          height: 16px;
          border-radius: 4px;
          flex-shrink: 0;
        }
        .pdf-legend-label {
          flex: 1;
          color: #26221e;
        }
        .pdf-legend-value {
          font-weight: 500;
          color: #69625a;
        }
        .pdf-legend-total {
          margin-top: 8px;
          padding-top: 12px;
          border-top: 1px solid #dcd4c5;
          font-size: 14px;
          display: flex;
          justify-content: space-between;
        }
        .pdf-bullet-critical li::marker {
          color: #d24138;
        }

        /* Action plan styles */
        .pdf-plan-intro {
          text-align: center;
          color: #69625a;
          font-size: 14px;
          margin-bottom: 24px;
        }
        .pdf-weeks-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 16px;
          margin-bottom: 24px;
        }
        .pdf-week-card {
          background: #fff;
          border-radius: 12px;
          padding: 20px;
          display: flex;
          gap: 16px;
          border: 1px solid #dcd4c5;
        }
        .pdf-week-badge {
          width: 40px;
          height: 40px;
          background: linear-gradient(135deg, #c9a86c 0%, #a67c3d 100%);
          color: #fff;
          border-radius: 50%;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 18px;
          font-weight: 700;
          flex-shrink: 0;
        }
        .pdf-week-content {
          flex: 1;
        }
        .pdf-week-title {
          font-size: 14px;
          font-weight: 600;
          color: #8e6c3a;
          margin-bottom: 8px;
        }
        .pdf-week-tasks {
          margin: 0;
          padding-left: 18px;
          font-size: 12px;
          line-height: 1.6;
          color: #26221e;
        }
        .pdf-week-tasks li {
          margin-bottom: 4px;
        }

        /* QR section */
        .pdf-cta-qr-section {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 32px;
          margin-bottom: 24px;
        }
        .pdf-cta-qr {
          text-align: center;
        }
        .pdf-qr-label {
          font-size: 11px;
          color: #69625a;
          margin-top: 8px;
        }
      </style>
    `;

    // Show loading
    const downloadBtn = document.getElementById("downloadPdf");
    const originalText = downloadBtn ? downloadBtn.textContent : "";
    if (downloadBtn) {
      downloadBtn.textContent = "Генерация PDF...";
      downloadBtn.disabled = true;
    }

    try {
      const doc = new jsPDF({
        orientation: "portrait",
        unit: "px",
        format: [800, 1131],
        hotfixes: ["px_scaling"]
      });

      for (let i = 0; i < pages.length; i++) {
        container.innerHTML = pdfStyles + pages[i];

        // Wait for fonts to load
        await document.fonts.ready;

        const canvas = await html2canvas(container, {
          scale: 2,
          useCORS: true,
          allowTaint: true,
          backgroundColor: "#fcf9f4",
          logging: false
        });

        const imgData = canvas.toDataURL("image/jpeg", 0.95);

        if (i > 0) {
          doc.addPage([800, 1131]);
        }

        doc.addImage(imgData, "JPEG", 0, 0, 800, 1131);
      }

      // Clear container
      container.innerHTML = "";

      // Save
      doc.save("аудит-записи-" + new Date().toISOString().slice(0, 10) + ".pdf");
    } catch (err) {
      console.error("PDF generation error:", err);
      // Fallback to old method
      generatePdf();
    } finally {
      if (downloadBtn) {
        downloadBtn.textContent = originalText;
        downloadBtn.disabled = false;
      }
    }
  }

  // Bind PDF download button
  const pdfBtn = document.getElementById("downloadPdf");
  if (pdfBtn) {
    pdfBtn.addEventListener("click", function() {
      if (typeof html2canvas !== "undefined") {
        generatePdfPremium();
      } else {
        generatePdf();
      }
    });
  }
})();
