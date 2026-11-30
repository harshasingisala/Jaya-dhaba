import React from 'react';
import { motion } from 'framer-motion';
import ResponsiveImage from './ResponsiveImage';

/**
 * JAYA DHABA — ABOUT OWNER (HERITAGE RESTORED)
 * Replicated exactly from the design specification.
 */
export default function AboutOwner() {
  return (
    <section id="owner" className="py-24 px-6 md:px-20 bg-[var(--bg-primary)]">
      <div className="max-w-[1300px] mx-auto">
        
        {/* GOLD BORDERED CONTAINER */}
        <motion.div 
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          className="grid grid-cols-1 md:grid-cols-2 border-[4px] shadow-2xl"
          style={{ borderColor: 'var(--gold-brand)', backgroundColor: 'var(--bg-primary)' }}
        >
          
          {/* IMAGE SIDE */}
          <div className="relative aspect-[9/16] md:h-auto border-b md:border-b-0 md:border-r border-[var(--gold-brand)]">
            <ResponsiveImage src="/assets/owner-portrait.webp" alt="Owner at desk" width="576" height="1024" loading="lazy" sizes="(max-width: 768px) 100vw, 50vw" className="w-full h-full object-cover" />
          </div>

          {/* TEXT SIDE */}
          <div className="p-10 md:p-16 flex flex-col justify-center space-y-8">
            <h2 
              className="text-4xl md:text-5xl font-bold leading-tight"
              style={{ fontFamily: "'Playfair Display', serif", color: 'var(--brown-brand)' }}
            >
              Our Dhaba in East Marredpally
            </h2>
            
            <div className="space-y-6 text-base md:text-lg text-gray-800 leading-relaxed font-medium">
              <p>
                Jaya Dhaba has been serving East Marredpally since 2016. You will find us next to Deccan Club in Teachers Colony, Secunderabad, open every day from 11 AM to 11 PM.
              </p>
              <p>
                Our food is 100% halal. People come for chicken 65, biryani, butter chicken with butter roti, and we have vegetarian dishes too, including paneer biryani.
              </p>
              <p>
                Eat with us, or order home. Delivery is free above ₹300 in nearby areas, and we are also on Zomato and Swiggy.
              </p>
            </div>
          </div>

        </motion.div>
      </div>
    </section>
  );
}
